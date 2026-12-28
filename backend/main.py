import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, time as datetime_time, timedelta, timezone
from typing import Callable, Literal
from urllib.parse import urlencode
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError

import agents
import media_pipeline
import production_pipeline
import storage_pipeline
from text_normalization import normalize_text
from db import (
    IS_SQLITE,
    AgentRun,
    Base,
    ConnectedAccount,
    ContentItem,
    OAuthState,
    PipelineRun,
    ProductionJob,
    ScheduledPost,
    Session,
    ensure_tenant_schema,
    ensure_production_job_stage_columns,
    engine,
    recover_stale_production_jobs,
    utcnow,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("app")

AGENTS = ("trend-research", "content-script", "optimization", "n8n-publish")
DEFAULT_ORIGINS = "https://multi-agent-ai-automation.vercel.app,https://frontend-livc.vercel.app,http://localhost:5173"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    ensure_production_job_stage_columns()
    ensure_tenant_schema()
    stale_after_seconds = _production_job_stale_seconds()
    recovered = recover_stale_production_jobs(
        stale_after_seconds=stale_after_seconds,
        include_recent=True,
    )
    if recovered:
        log.warning("production_reaper recovered=%s reason=stale_on_startup", recovered)
    reaper = asyncio.create_task(_production_job_reaper(stale_after_seconds))
    scheduled_runner = asyncio.create_task(_scheduled_post_runner())
    try:
        yield
    finally:
        scheduled_runner.cancel()
        try:
            await scheduled_runner
        except asyncio.CancelledError:
            pass
        reaper.cancel()
        try:
            await reaper
        except asyncio.CancelledError:
            pass


def _production_job_stale_seconds() -> int:
    raw = os.getenv("PRODUCTION_JOB_STALE_SECONDS", "").strip() or "600"
    try:
        seconds = int(raw)
    except ValueError as exc:
        raise RuntimeError("PRODUCTION_JOB_STALE_SECONDS must be an integer") from exc
    if not 60 <= seconds <= 86_400:
        raise RuntimeError("PRODUCTION_JOB_STALE_SECONDS must be between 60 and 86400")
    return seconds


async def _production_job_reaper(stale_after_seconds: int) -> None:
    interval_seconds = min(60, max(10, stale_after_seconds // 4))
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            recovered = await asyncio.to_thread(
                recover_stale_production_jobs,
                stale_after_seconds=stale_after_seconds,
            )
        except Exception as exc:
            log.error("production_reaper event=error error_type=%s", type(exc).__name__)
            continue
        if recovered:
            log.warning("production_reaper recovered=%s reason=stale_timeout", recovered)


app = FastAPI(title="Multi-Agent AI Automation", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip().rstrip("/") for o in (os.getenv("CORS_ORIGINS") or DEFAULT_ORIGINS).split(",") if o.strip()],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


def require_token(authorization: str = Header(default="")) -> str:
    provided = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    tenant_keys_raw = os.getenv("TENANT_API_KEYS", "").strip()
    candidates: list[tuple[str, str]] = []
    default_tenant = os.getenv("DEFAULT_TENANT_ID", "default").strip() or "default"
    if tenant_keys_raw:
        try:
            configured = json.loads(tenant_keys_raw)
        except json.JSONDecodeError as exc:
            raise HTTPException(503, "TENANT_API_KEYS must be a JSON object mapping API keys to tenant IDs") from exc
        if not isinstance(configured, dict) or any(
            not isinstance(key, str) or not key or not isinstance(value, str) or not value.strip()
            for key, value in configured.items()
        ):
            raise HTTPException(503, "TENANT_API_KEYS must map non-empty API keys to tenant IDs")
        candidates.extend((key, value.strip()) for key, value in configured.items())
    legacy_token = os.getenv("API_ACCESS_TOKEN", "").strip()
    if legacy_token:
        candidates.append((legacy_token, default_tenant))
    if not candidates and IS_SQLITE:
        return default_tenant
    for candidate, tenant_id in candidates:
        if secrets.compare_digest(provided.encode("utf-8"), candidate.encode("utf-8")):
            return tenant_id
    raise HTTPException(401, "Missing or wrong access token")


api = APIRouter(prefix="/api", dependencies=[Depends(require_token)])


class RunInput(BaseModel):
    topic: str = Field(default="", max_length=1000)  # topic, or the goal for optimization
    platform: str = Field(default="Instagram Reels", min_length=1, max_length=40)
    content_item_id: int | None = Field(default=None, ge=1, le=2_147_483_647)


class PipelineInput(BaseModel):
    topic: str = Field(min_length=1, max_length=1000)
    platform: Literal["Instagram Reels", "YouTube Shorts", "Facebook", "LinkedIn"]
    dry_run: bool = True
    idempotency_key: str = Field(min_length=1, max_length=255)
    webhook_url: str | None = Field(default=None, max_length=2000)
    media_url: str | None = Field(default=None, max_length=2000)
    publish_at: datetime | None = None
    auto_render: bool = False

    @field_validator("media_url", "webhook_url", mode="before")
    @classmethod
    def strip_optional_urls(cls, value):
        return value.strip() or None if isinstance(value, str) else value


class ScheduleInput(BaseModel):
    mode: Literal["manual", "cron", "queue"] = "manual"
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    run_at_iso: datetime | None = None
    slots: list[str] | None = Field(default=None, max_length=24)
    jitter_minutes: int = Field(default=0, ge=0, le=120)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError("timezone must be a valid IANA timezone") from exc
        return value

    @field_validator("slots")
    @classmethod
    def validate_slots(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return values
        if not values:
            raise ValueError("slots must contain at least one local time")
        if any(not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", slot) for slot in values):
            raise ValueError("slots must use 24-hour HH:MM local time")
        if len(set(values)) != len(values):
            raise ValueError("slots must not contain duplicates")
        return values

    @model_validator(mode="after")
    def validate_schedule_fields(self):
        if self.mode == "cron" and (self.run_at_iso is None) == (self.slots is None):
            raise ValueError("cron schedule requires exactly one of run_at_iso or slots")
        if self.mode != "cron" and (self.run_at_iso is not None or self.slots is not None):
            raise ValueError("run_at_iso and slots are only valid for cron schedules")
        return self


class AutoProduceInput(BaseModel):
    niche: str = Field(min_length=1, max_length=1000)
    platform: Literal["Instagram Reels", "YouTube Shorts", "Facebook", "LinkedIn"]
    language: Literal["en-US", "hi-IN", "bn-IN", "es-ES", "fr-FR", "pt-BR"] | None = None
    dry_run: bool = False
    idempotency_key: str | None = Field(default=None, max_length=255)
    publish_at: datetime | None = None
    target_account_ids: list[int] = Field(default_factory=list, max_length=10)
    schedule: ScheduleInput = Field(default_factory=ScheduleInput)
    post_type: Literal["video", "image"] = "video"
    genre: Literal[
        "auto", "cinematic_story", "documentary", "tech_business", "history_mystery",
        "horror_thriller", "cartoon_kids", "mythology_spiritual", "brand_ad", "custom",
    ] = "auto"
    visual_style: Literal[
        "real_cinematic", "3d_animated", "2d_cartoon", "motion_graphic",
        "anime", "mythic", "sci_fi", "noir", "documentary",
    ] = "real_cinematic"
    animation_mode: Literal["auto", "generative", "stock"] = "auto"
    format_length: Literal["short", "episode", "film"] = "short"
    narrative_mode: Literal["single", "episode"] = "single"
    series_id: str | None = Field(default=None, max_length=128)
    episode_number: int | None = Field(default=None, ge=1, le=100_000)
    world_consistency: str | None = Field(default=None, max_length=5000)
    caption: str | None = Field(default=None, max_length=5000)
    hashtags: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("niche", "idempotency_key", "series_id", "world_consistency", "caption", mode="before")
    @classmethod
    def strip_auto_produce_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("hashtags", mode="before")
    @classmethod
    def normalize_hashtags(cls, values):
        if values is None:
            return []
        if not isinstance(values, list):
            return values
        normalized = []
        for value in values:
            if not isinstance(value, str):
                raise ValueError("hashtags must be strings")
            tag = value.strip()
            if not tag:
                continue
            tag = tag if tag.startswith("#") else f"#{tag}"
            if len(tag) > 64:
                raise ValueError("hashtags must be at most 64 characters")
            if tag.casefold() not in {existing.casefold() for existing in normalized}:
                normalized.append(tag)
        return normalized

    @model_validator(mode="after")
    def validate_narrative(self):
        if self.narrative_mode == "episode" and (not self.series_id or self.episode_number is None):
            raise ValueError("episode mode requires series_id and episode_number")
        if self.narrative_mode == "single" and self.episode_number is not None:
            raise ValueError("episode_number is only valid in episode mode")
        return self


class GenerateSchedulePlanInput(BaseModel):
    niche: str = Field(min_length=1, max_length=1000)
    platform: Literal["Instagram Reels", "YouTube Shorts", "Facebook", "LinkedIn"] | None = None
    platforms: list[Literal["Instagram Reels", "YouTube Shorts", "Facebook", "LinkedIn"]] | None = Field(
        default=None, max_length=4,
    )
    days: int = Field(ge=1, le=90)
    start_date: date | None = None
    end_date: date | None = None
    days_of_week: list[Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]] | None = Field(
        default=None, max_length=7,
    )
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    slots: list[str] = Field(default_factory=lambda: ["09:30", "18:30"], max_length=24)
    content_mix: list[Literal["video", "image"]] = Field(
        default_factory=lambda: ["video", "image"], min_length=1, max_length=2,
    )
    language: Literal["en-US", "hi-IN", "bn-IN", "es-ES", "fr-FR", "pt-BR"] | None = None
    dry_run: bool = True
    target_account_ids: list[int] = Field(default_factory=list, max_length=10)
    genre: Literal[
        "auto", "cinematic_story", "documentary", "tech_business", "history_mystery",
        "horror_thriller", "cartoon_kids", "mythology_spiritual", "brand_ad", "custom",
    ] = "auto"
    visual_style: Literal[
        "real_cinematic", "3d_animated", "2d_cartoon", "motion_graphic",
        "anime", "mythic", "sci_fi", "noir", "documentary",
    ] = "real_cinematic"
    animation_mode: Literal["auto", "generative", "stock"] = "auto"
    format_length: Literal["short", "episode", "film"] = "short"

    @field_validator("niche", mode="before")
    @classmethod
    def strip_niche(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("platforms")
    @classmethod
    def validate_platforms(cls, values):
        if values is not None and (not values or len(set(values)) != len(values)):
            raise ValueError("platforms must contain unique publishing platforms")
        return values

    @field_validator("days_of_week")
    @classmethod
    def validate_days_of_week(cls, values):
        if values is not None and (not values or len(set(values)) != len(values)):
            raise ValueError("days_of_week must contain unique weekdays")
        return values

    @field_validator("content_mix")
    @classmethod
    def validate_content_mix(cls, values):
        if len(set(values)) != len(values):
            raise ValueError("content_mix must not contain duplicates")
        return values

    @model_validator(mode="after")
    def validate_schedule_fields(self):
        if not self.platform and not self.platforms:
            raise ValueError("platform or platforms is required")
        ScheduleInput(mode="cron", timezone=self.timezone, slots=self.slots)
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        if self.end_date and self.start_date and (self.end_date - self.start_date).days + 1 > 90:
            raise ValueError("date range must not exceed 90 days")
        return self

    @property
    def selected_platforms(self) -> list[str]:
        return self.platforms or ([self.platform] if self.platform else [])


class ProductionMetricsPatch(BaseModel):
    views: int | None = Field(default=None, ge=0)
    likes: int | None = Field(default=None, ge=0)
    shares: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    estimated_earnings_usd: float | None = Field(default=None, ge=0, allow_inf_nan=False)


OAUTH_PROVIDERS = {
    "youtube": {
        "client_id_env": "YOUTUBE_OAUTH_CLIENT_ID",
        "client_secret_env": "YOUTUBE_OAUTH_CLIENT_SECRET",
        "authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "scopes": "openid email https://www.googleapis.com/auth/youtube.upload",
        "token_method": "POST",
    },
    "instagram": {
        "client_id_env": "INSTAGRAM_OAUTH_CLIENT_ID",
        "client_secret_env": "INSTAGRAM_OAUTH_CLIENT_SECRET",
        "authorize_url": "https://www.facebook.com/v21.0/dialog/oauth",
        "token_url": "https://graph.facebook.com/v21.0/oauth/access_token",
        "scopes": "instagram_basic,instagram_content_publish,pages_show_list",
        "token_method": "GET",
    },
    "facebook": {
        "client_id_env": "FACEBOOK_OAUTH_CLIENT_ID",
        "client_secret_env": "FACEBOOK_OAUTH_CLIENT_SECRET",
        "authorize_url": "https://www.facebook.com/v21.0/dialog/oauth",
        "token_url": "https://graph.facebook.com/v21.0/oauth/access_token",
        "scopes": "pages_show_list,pages_read_engagement,pages_manage_posts,publish_video",
        "token_method": "GET",
    },
    "linkedin": {
        "client_id_env": "LINKEDIN_OAUTH_CLIENT_ID",
        "client_secret_env": "LINKEDIN_OAUTH_CLIENT_SECRET",
        "authorize_url": "https://www.linkedin.com/oauth/v2/authorization",
        "token_url": "https://www.linkedin.com/oauth/v2/accessToken",
        "scopes": "openid profile w_member_social",
        "token_method": "POST",
    },
}


def _oauth_config(platform: str) -> dict:
    config = OAUTH_PROVIDERS.get(platform)
    if config is None:
        raise HTTPException(404, "Unsupported integration platform")
    client_id = os.getenv(config["client_id_env"], "").strip()
    client_secret = os.getenv(config["client_secret_env"], "").strip()
    encryption_key = os.getenv("OAUTH_ENCRYPTION_KEY", "").strip()
    redirect_base = os.getenv("OAUTH_REDIRECT_BASE_URL", "").strip().rstrip("/")
    missing = [
        name for name, value in (
            (config["client_id_env"], client_id),
            (config["client_secret_env"], client_secret),
            ("OAUTH_ENCRYPTION_KEY", encryption_key),
            ("OAUTH_REDIRECT_BASE_URL", redirect_base),
        ) if not value
    ]
    if missing:
        raise HTTPException(503, f"Integration is not configured: {', '.join(missing)}")
    try:
        Fernet(encryption_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise HTTPException(503, "OAUTH_ENCRYPTION_KEY must be a valid Fernet key") from exc
    return {
        **config,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": f"{redirect_base}/integrations/{platform}/callback",
    }


def _fernet() -> Fernet:
    key = os.getenv("OAUTH_ENCRYPTION_KEY", "").strip()
    if not key:
        raise HTTPException(503, "OAUTH_ENCRYPTION_KEY is required for connected accounts")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise HTTPException(503, "OAUTH_ENCRYPTION_KEY must be a valid Fernet key") from exc


def _encrypt_oauth_token(token: str) -> str:
    return _fernet().encrypt(token.encode("utf-8")).decode("ascii")


def _decrypt_oauth_token(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError) as exc:
        raise HTTPException(503, "Stored integration token cannot be decrypted; verify OAUTH_ENCRYPTION_KEY") from exc


def _oauth_json(method: str, url: str, **kwargs) -> dict:
    response = httpx.request(method, url, timeout=20, **kwargs)
    if response.status_code >= 400:
        raise RuntimeError(f"Provider returned HTTP {response.status_code}")
    result = response.json()
    if not isinstance(result, dict):
        raise RuntimeError("Provider returned an invalid response")
    return result


def _oauth_token_data(platform: str, config: dict, code: str | None = None, refresh_token: str | None = None) -> dict:
    if refresh_token:
        payload = {
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }
    else:
        payload = {
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": config["redirect_uri"],
        }
    method = "GET" if platform in {"instagram", "facebook"} else config["token_method"]
    if method == "GET":
        if refresh_token:
            payload = {
                "grant_type": "fb_exchange_token",
                "client_id": config["client_id"],
                "client_secret": config["client_secret"],
                "fb_exchange_token": refresh_token,
            }
        data = _oauth_json(method, config["token_url"], params=payload)
    else:
        data = _oauth_json(method, config["token_url"], data=payload)
    if isinstance(data.get("data"), dict):
        data = data["data"]
    if not isinstance(data.get("access_token"), str):
        raise RuntimeError("Provider response did not contain an access token")
    return data


def _oauth_account_profile(platform: str, access_token: str) -> tuple[str, str]:
    headers = {"Authorization": f"Bearer {access_token}"}
    if platform == "youtube":
        profile = _oauth_json(
            "GET",
            "https://www.googleapis.com/youtube/v3/channels",
            headers=headers,
            params={"part": "snippet", "mine": "true"},
        )
        items = profile.get("items")
        if not isinstance(items, list) or not items or not isinstance(items[0], dict):
            raise RuntimeError("No YouTube channel is available to this OAuth account")
        item = items[0]
        snippet = item.get("snippet") if isinstance(item.get("snippet"), dict) else {}
        external_id, handle = item.get("id"), snippet.get("customUrl") or snippet.get("title")
    elif platform == "instagram":
        profile = _oauth_json(
            "GET", "https://graph.facebook.com/v21.0/me/accounts",
            headers=headers,
            params={"fields": "id,name,instagram_business_account{id,username}"},
        )
        pages = profile.get("data")
        linked_account = None
        if isinstance(pages, list):
            for page in pages:
                business_account = page.get("instagram_business_account") if isinstance(page, dict) else None
                if isinstance(business_account, dict):
                    linked_account = business_account
                    break
        external_id = linked_account.get("id") if linked_account else None
        handle = linked_account.get("username") if linked_account else None
    elif platform == "facebook":
        profile = _oauth_json(
            "GET",
            "https://graph.facebook.com/v21.0/me/accounts",
            headers=headers,
            params={"fields": "id,name,access_token"},
        )
        pages = profile.get("data")
        page = pages[0] if isinstance(pages, list) and pages and isinstance(pages[0], dict) else {}
        external_id, handle = page.get("id"), page.get("name")
    else:
        profile = _oauth_json("GET", "https://api.linkedin.com/v2/userinfo", headers=headers)
        external_id, handle = profile.get("sub"), profile.get("name") or profile.get("email")
    if not isinstance(external_id, str) or not external_id or not isinstance(handle, str) or not handle:
        raise RuntimeError("Provider profile did not contain an account identity")
    return external_id[:255], handle[:255]


def _account_status(account: ConnectedAccount) -> str:
    if account.expires_at and account.expires_at <= utcnow():
        return "expired"
    return "connected"


def _connected_account_dict(account: ConnectedAccount) -> dict:
    return {
        "id": account.id,
        "platform": account.platform,
        "handle": account.handle,
        "status": _account_status(account),
        "expires_at": _iso_utc(account.expires_at),
        "connected_at": _iso_utc(account.created_at),
    }


INTEGRATION_PUBLISH_ENV = {
    "youtube": ("ACTIVEPIECES_YOUTUBE_WEBHOOK_URL", "YOUTUBE_PUBLISH_WEBHOOK_URL"),
    "instagram": ("ACTIVEPIECES_INSTAGRAM_WEBHOOK_URL", "INSTAGRAM_PUBLISH_WEBHOOK_URL"),
    "facebook": ("ACTIVEPIECES_FACEBOOK_WEBHOOK_URL", "FACEBOOK_PUBLISH_WEBHOOK_URL"),
    "linkedin": ("ACTIVEPIECES_LINKEDIN_WEBHOOK_URL", "LINKEDIN_PUBLISH_WEBHOOK_URL"),
}


def _integrations_response(tenant_id: str) -> dict:
    with Session() as db:
        accounts = db.scalars(
            select(ConnectedAccount)
            .where(ConnectedAccount.tenant_id == tenant_id)
            .order_by(ConnectedAccount.platform, ConnectedAccount.handle)
        ).all()
    connected_platforms = {
        account.platform
        for account in accounts
        if _account_status(account) == "connected"
    }
    global_publish_webhook = bool(agents.env("ACTIVEPIECES_WEBHOOK_URL"))
    platforms = []
    for platform in OAUTH_PROVIDERS:
        if platform in connected_platforms:
            status, source = "connected", "oauth"
        elif global_publish_webhook or any(
            agents.env(variable) for variable in INTEGRATION_PUBLISH_ENV[platform]
        ):
            status, source = "connected", "activepieces"
        else:
            status, source = "not_connected", None
        platforms.append({"platform": platform, "status": status, "source": source})
    return {
        "accounts": [_connected_account_dict(account) for account in accounts],
        "platforms": platforms,
    }


HOOK_WORDS = re.compile(r"\b[\w]+(?:['’][\w]+)?\b")
HOOK_SPECIFICITY = re.compile(
    r"\b\d+(?:\.\d+)?%?\b|\b(one|two|three|four|five|six|seven|eight|nine|ten|"
    r"first|second|third|before|after|but|versus|vs|instead|unlike|however|"
    r"get|gain|save|earn|increase|reduce|double|build|create|achieve|transform|"
    r"learn|discover|avoid|fix|turn)\b",
    re.IGNORECASE,
)
CLICKBAIT_FILLER = re.compile(
    r"\b(you won't believe|you will not believe|shocking|mind[- ]blowing|"
    r"must see|secret they don't want|this one trick|unbelievable|"
    r"jaw[- ]dropping|game changer|insane)\b",
    re.IGNORECASE,
)
PLATFORM_FLAGS = {
    "Instagram Reels": "ENABLE_IG",
    "YouTube Shorts": "ENABLE_YT",
    "Facebook": "ENABLE_FB",
    "LinkedIn": "ENABLE_LI",
}
PIPELINE_STATUSES = {"pending", "rendering", "hook_failed", "rendered", "dispatched", "posted", "failed"}
PRODUCTION_TERMINAL_STATUSES = {"completed", "failed", "hook_failed"}


def _topic_hash(topic: str) -> str:
    normalized = " ".join(normalize_text(topic).split()).casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _score_hook(hook: str) -> int:
    words = HOOK_WORDS.findall(hook)
    score = 30 if len(words) <= 12 else 15 if len(words) <= 16 else 0
    if hook.strip() and not re.search(r"\btbd\b|\[insert\]|\btodo\b", hook, re.IGNORECASE):
        score += 25
    if HOOK_SPECIFICITY.search(hook):
        score += 25
    if not (any(char.isalpha() for char in hook) and hook.isupper()) and not CLICKBAIT_FILLER.search(hook):
        score += 20
    return score


def _enabled_platform(platform: str) -> bool:
    return os.getenv(PLATFORM_FLAGS[platform], "").strip().lower() in {"1", "true", "yes", "on"}


def _find_pipeline_duplicate(db, tenant_id: str, idempotency_key: str, topic_hash: str) -> PipelineRun | None:
    return db.scalar(select(PipelineRun).where(
        PipelineRun.tenant_id == tenant_id,
        PipelineRun.idempotency_key == idempotency_key,
    )) or db.scalar(
        select(PipelineRun).where(
            PipelineRun.tenant_id == tenant_id,
            PipelineRun.topic_hash == topic_hash,
        )
    )


def _pipeline_response(
    run: PipelineRun,
    *,
    dry_run: bool,
    retries_used: int,
    deduplicated: bool,
    webhook_dispatched: bool,
    dispatch_status: str = "skipped",
    dispatch_reason: str | None = None,
) -> dict:
    return {
        "run_id": run.id,
        "idempotency_key": run.idempotency_key,
        "topic_hash": run.topic_hash,
        "platform": run.platform,
        "status": run.status,
        "hook_score": run.hook_score,
        "retries_used": retries_used,
        "dry_run": dry_run,
        "deduplicated": deduplicated,
        "webhook_dispatched": webhook_dispatched,
        "dispatch_status": dispatch_status,
        "dispatch_reason": dispatch_reason,
    }


def _production_job_dict(job: ProductionJob, *, deduplicated: bool = False) -> dict:
    current_stage = job.current_stage or {
        "queued": "researching",
        "researching": "researching",
        "scripting": "scripting",
        "rendering": "tts",
        "simulating_media": "scripting",
        "completed": "completed",
        "failed": "failed",
        "hook_failed": "failed",
    }.get(job.status, "failed")
    result = dict(job.result_json) if isinstance(job.result_json, dict) else {}
    trace = result.get("agent_trace")
    if isinstance(trace, list):
        trace_statuses = {
            "pending": "idle",
            "skipped": "skipped",
            "running": "running",
            "completed": "done",
            "done": "done",
            "failed": "failed",
            "idle": "idle",
        }
        public_trace = []
        for item in trace:
            if not isinstance(item, dict):
                continue
            agent_id = item.get("agent_id")
            if not isinstance(agent_id, str) or not agent_id:
                continue
            latency = item.get("latency_ms")
            raw_status = item.get("status")
            public_trace.append({
                "agent_id": agent_id,
                "role": item.get("role") if isinstance(item.get("role"), str) else agent_id,
                "status": trace_statuses.get(raw_status, "idle"),
                "latency_ms": (
                    max(0, latency)
                    if isinstance(latency, int) and raw_status not in {"pending", "skipped", "idle"}
                    else None
                ),
                **({"detail": item["detail"]} if isinstance(item.get("detail"), str) else {}),
                **(
                    {"hook_quality_warning": True}
                    if item.get("hook_quality_warning") is True
                    else {}
                ),
                **(
                    {"visual_fallback": True}
                    if item.get("visual_fallback") is True
                    else {}
                ),
            })
        result["agent_trace"] = public_trace
    media_result = result.get("media")
    media_result = media_result if isinstance(media_result, dict) else {}
    provider_errors = media_result.get("provider_errors")
    scene_video_providers = media_result.get("scene_video_providers")
    return {
        "job_id": job.id,
        "idempotency_key": job.idempotency_key,
        "niche": job.niche,
        "platform": job.platform,
        "post_type": job.post_type,
        "genre": job.genre,
        "visual_style": job.visual_style,
        "animation_mode": job.animation_mode,
        "style_anchor": job.style_anchor,
        "style_preset": result.get("style_preset", media_result.get("style_preset", job.visual_style)),
        "scenes": (
            result.get("scenes", media_result.get("scenes", []))
            if isinstance(result.get("scenes", media_result.get("scenes", [])), list)
            else []
        ),
        "format_length": job.format_length,
        "narrative_mode": job.narrative_mode,
        "series_id": job.series_id,
        "episode_number": job.episode_number,
        "world_consistency": job.world_consistency,
        "caption": job.caption,
        "hashtags": list(job.hashtags or []),
        "target_account_ids": list(job.target_account_ids or []),
        "language": job.language,
        "dry_run": job.dry_run,
        "status": job.status,
        "current_stage": current_stage,
        "stage_updated_at": _iso_utc(job.stage_updated_at or job.updated_at),
        "selected_topic": job.selected_topic,
        "angle_summary": job.angle_summary,
        "script": job.script_json,
        "media_url": job.media_url,
        "video_provider": result.get("video_provider", media_result.get("video_provider")),
        "scene_video_providers": (
            result.get("scene_video_providers", scene_video_providers)
            if isinstance(result.get("scene_video_providers", scene_video_providers), list)
            else []
        ),
        "provider_errors": (
            result.get("provider_errors", provider_errors)
            if isinstance(result.get("provider_errors", provider_errors), list)
            else []
        ),
        "pipeline_run_id": job.pipeline_run_id,
        "views": job.views,
        "likes": job.likes,
        "shares": job.shares,
        "comments": job.comments,
        "estimated_earnings_usd": job.estimated_earnings_usd,
        "publish_at": _iso_utc(job.publish_at),
        "result": result,
        "error": job.error_message,
        "created_at": _iso_utc(job.created_at),
        "updated_at": _iso_utc(job.updated_at),
        "deduplicated": deduplicated,
    }


def _scheduled_post_dict(post: ScheduledPost) -> dict:
    payload = dict(post.payload_json or {})
    return {
        "scheduled_post_id": post.id,
        "idempotency_key": post.idempotency_key,
        "schedule": dict(post.schedule_json or {}),
        "niche": payload.get("niche"),
        "platform": payload.get("platform"),
        "post_type": payload.get("post_type", "video"),
        "genre": payload.get("genre", "auto"),
        "visual_style": payload.get("visual_style", "real_cinematic"),
        "animation_mode": payload.get("animation_mode", "auto"),
        "format_length": payload.get("format_length", "short"),
        "narrative_mode": payload.get("narrative_mode", "single"),
        "series_id": payload.get("series_id"),
        "episode_number": payload.get("episode_number"),
        "world_consistency": payload.get("world_consistency"),
        "status": post.status,
        "next_run_at": _iso_utc(post.next_run_at),
        "last_run_at": _iso_utc(post.last_run_at),
        "last_job_id": post.last_job_id,
        "last_job_status": post.last_job_status,
        "last_error": post.last_error,
        "created_at": _iso_utc(post.created_at),
        "updated_at": _iso_utc(post.updated_at),
    }


def _episode_summaries(
    tenant_id: str,
    series_id: str | None,
    episode_number: int | None,
) -> list[dict]:
    if not series_id or episode_number is None:
        return []
    with Session() as db:
        prior_jobs = db.scalars(
            select(ProductionJob)
            .where(
                ProductionJob.tenant_id == tenant_id,
                ProductionJob.series_id == series_id,
                ProductionJob.episode_number < episode_number,
                ProductionJob.status == "completed",
            )
            .order_by(ProductionJob.episode_number.desc(), ProductionJob.id.desc())
            .limit(8)
        ).all()
    summaries = []
    for previous in reversed(prior_jobs):
        script = previous.script_json if isinstance(previous.script_json, dict) else {}
        summaries.append({
            "episode_number": previous.episode_number,
            "topic": previous.selected_topic,
            "title": script.get("title"),
            "hook": script.get("hook"),
            "summary": normalize_text(
                script.get("description") or script.get("caption") or script.get("voiceover") or ""
            )[:1200],
        })
    return summaries


def _update_production_job(job_id: int, **values) -> None:
    now = utcnow()
    values.setdefault("updated_at", now)
    if "current_stage" in values:
        values.setdefault("stage_updated_at", values["updated_at"])
    with Session() as db:
        job = db.get(ProductionJob, job_id)
        if not job:
            log.error("Production job %s disappeared before update", job_id)
            return
        for key, value in values.items():
            setattr(job, key, value)
        db.commit()


def _production_metrics(db, tenant_id: str) -> dict:
    job_scope = ProductionJob.tenant_id == tenant_id
    job_count = db.scalar(select(func.count()).select_from(ProductionJob).where(job_scope)) or 0
    published_count = db.scalar(
        select(func.count(ProductionJob.id))
        .join(PipelineRun, ProductionJob.pipeline_run_id == PipelineRun.id)
        .where(
            job_scope,
            (PipelineRun.status == "posted")
            | (
                PipelineRun.external_post_id.is_not(None)
                & (PipelineRun.external_post_id != "")
            )
        )
    ) or 0
    totals = {
        column: int(db.scalar(
            select(func.coalesce(func.sum(getattr(ProductionJob, column)), 0)).where(job_scope)
        ) or 0)
        for column in ("views", "likes", "shares", "comments")
    }
    earnings = db.scalar(
        select(func.coalesce(func.sum(ProductionJob.estimated_earnings_usd), 0.0)).where(job_scope)
    ) or 0.0
    return {
        "jobs": int(job_count),
        "published": int(published_count),
        **totals,
        "estimated_earnings_usd": round(float(earnings), 2),
    }


def _ffmpeg_available() -> bool:
    configured = os.getenv("FFMPEG_BIN", "ffmpeg").strip() or "ffmpeg"
    if os.path.isfile(configured):
        return True
    return shutil.which(configured) is not None


def _missing_group(
    component: str,
    options: tuple[tuple[str, ...], ...],
    *,
    required_values: dict[tuple[str, ...], dict[str, str]] | None = None,
) -> dict:
    return {
        "component": component,
        "options": [
            _missing_option(option, (required_values or {}).get(option, {}))
            for option in options
        ],
    }


def _missing_option(option: tuple[str, ...], required_values: dict[str, str]) -> dict:
    missing_env = [
        name for name in option
        if not agents.env(name)
        or (
            name in required_values
            and agents.env(name).lower() != required_values[name].lower()
        )
    ]
    result = {
        "required_env": list(option),
        "missing_env": missing_env or list(option),
    }
    if required_values:
        result["required_values"] = required_values
    return result


def _production_missing(*, platform: str | None = None, post_type: str = "video") -> list[dict]:
    missing = []
    if not agents.llm_provider():
        missing.append(_missing_group("research", (("GEMINI_API_KEY",), ("GROQ_API_KEY",))))
    if not storage_pipeline.is_configured():
        missing.append(_missing_group(
            "storage",
            (
                ("CLOUDINARY_URL",),
                ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"),
                ("MEDIA_UPLOAD_URL", "MEDIA_UPLOAD_API_KEY"),
            ),
        ))
    if post_type == "video" and not media_pipeline.tts_is_configured():
        missing.append(_missing_group(
            "tts",
            (
                ("MEDIA_TTS_URL", "MEDIA_TTS_API_KEY"),
                ("TTS_PROVIDER",),
            ),
            required_values={("TTS_PROVIDER",): {"TTS_PROVIDER": "edge"}},
        ))
    visuals_configured = (
        media_pipeline.visuals_are_configured() or media_pipeline.video_gen_is_configured()
        if post_type == "video"
        else media_pipeline.image_visual_provider() is not None
    )
    if not visuals_configured:
        visual_options = [
            ("MEDIA_VISUAL_URL", "MEDIA_VISUAL_API_KEY"),
            ("PEXELS_API_KEY",),
            ("UNSPLASH_ACCESS_KEY",),
        ]
        if post_type == "video":
            visual_options.extend([
                ("COVERR_API_KEY",),
                ("RUNWAYML_API_SECRET",),
            ])
            visual_options.append(("VIDEO_GEN_URL", "VIDEO_GEN_API_KEY"))
        missing.append(_missing_group(
            "visuals",
            tuple(visual_options),
        ))
    if post_type == "video" and not _ffmpeg_available():
        missing.append(_missing_group("ffmpeg", (("FFMPEG_BIN",),)))
    if not agents.env("ACTIVEPIECES_WEBHOOK_URL"):
        missing.append(_missing_group("webhook", (("ACTIVEPIECES_WEBHOOK_URL",),)))
    if platform and not _enabled_platform(platform):
        missing.append(_missing_group("platform", ((PLATFORM_FLAGS[platform],),)))
    return missing


def _handoff_produced_video(
    *,
    job_id: int,
    tenant_id: str,
    idempotency_key: str,
    target_account_ids: list[int],
    platform: str,
    publish_at: datetime | None,
    production: dict,
    on_step: Callable[[str], None] | None = None,
) -> dict:
    if not _enabled_platform(platform):
        return {"dispatch_status": "skipped", "dispatch_reason": f"{PLATFORM_FLAGS[platform]} is disabled."}
    webhook_url = agents.env("ACTIVEPIECES_WEBHOOK_URL")
    if not webhook_url:
        return {"dispatch_status": "skipped", "dispatch_reason": "ACTIVEPIECES_WEBHOOK_URL is not configured."}

    topic = production["selected_topic"]
    topic_hash = _topic_hash(topic)
    existing_result = None
    existing_run_id = None
    target_accounts = []
    with Session() as db:
        if target_account_ids:
            accounts = db.scalars(select(ConnectedAccount).where(
                ConnectedAccount.tenant_id == tenant_id,
                ConnectedAccount.id.in_(target_account_ids),
            )).all()
            if len(accounts) != len(target_account_ids) or any(
                _account_status(account) != "connected" for account in accounts
            ):
                return {
                    "dispatch_status": "skipped",
                    "dispatch_reason": "A selected connected account was disconnected or expired before publishing.",
                }
            target_accounts = [
                {"account_id": account.id, "platform": account.platform, "handle": account.handle}
                for account in accounts
            ]
        existing = _find_pipeline_duplicate(db, tenant_id, idempotency_key, topic_hash)
        if existing:
            existing_run_id = existing.id
            existing_result = _pipeline_response(
                existing,
                dry_run=False,
                retries_used=production["retries_used"],
                deduplicated=True,
                webhook_dispatched=False,
                dispatch_status="deduplicated",
                dispatch_reason="An existing run matched the idempotency key or normalized topic.",
            )
        else:
            content = ContentItem(
                tenant_id=tenant_id,
                title=production["script"]["title"][:300],
                platform=platform,
                script_json=production["script"],
            )
            run = PipelineRun(
                tenant_id=tenant_id,
                idempotency_key=idempotency_key,
                topic_hash=topic_hash,
                platform=platform,
                hook_score=production["hook_score"],
                status="pending" if production["hook_score"] >= 70 else "hook_failed",
            )
            db.add(content)
            db.add(run)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                existing = _find_pipeline_duplicate(db, tenant_id, idempotency_key, topic_hash)
                if not existing:
                    raise
                existing_run_id = existing.id
                existing_result = _pipeline_response(
                    existing,
                    dry_run=False,
                    retries_used=production["retries_used"],
                    deduplicated=True,
                    webhook_dispatched=False,
                    dispatch_status="deduplicated",
                    dispatch_reason="An existing run matched the idempotency key or normalized topic.",
                )
            if existing_result is None:
                db.refresh(content)
                db.refresh(run)
                content_item_id = content.id
                run_id = run.id
    if existing_result is not None:
        _update_production_job(job_id, pipeline_run_id=existing_run_id)
        return existing_result
    _update_production_job(job_id, pipeline_run_id=run_id)

    if production["hook_score"] < 70:
        return _pipeline_response(
            run,
            dry_run=False,
            retries_used=production["retries_used"],
            deduplicated=False,
            webhook_dispatched=False,
            dispatch_status="skipped",
            dispatch_reason=f"Hook score {production['hook_score']} is below the required threshold of 70.",
        )

    try:
        if on_step:
            on_step("webhook_start")
        payload = _activepieces_payload(
            content_item_id=content_item_id,
            idempotency_key=idempotency_key,
            topic_hash=topic_hash,
            platform=platform,
            script=production["script"],
            media_url=production["media_url"],
            publish_at=publish_at,
            dry_run=False,
            hook_score=production["hook_score"],
            target_accounts=target_accounts,
            post_type=production.get("post_type", "video"),
            genre=production.get("genre", "auto"),
            visual_style=production.get("visual_style", "real_cinematic"),
            format_length=production.get("format_length", "short"),
            narrative_mode=production.get("narrative_mode", "single"),
            series_id=production.get("series_id"),
            episode_number=production.get("episode_number"),
            world_consistency=production.get("world_consistency"),
        )
        response = agents.send_to_activepieces(payload, webhook_url)
        response = response if isinstance(response, dict) else {}
        external_post_id = response.get("external_post_id")
        video_url = response.get("video_url")
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            run.video_url = video_url if isinstance(video_url, str) else production["media_url"]
            run.external_post_id = external_post_id if isinstance(external_post_id, str) else None
            reported_status = response.get("status")
            if reported_status in PIPELINE_STATUSES:
                run.status = reported_status
            elif run.external_post_id:
                run.status = "posted"
            else:
                run.status = "dispatched"
            db.commit()
        if on_step:
            on_step("webhook_done")
        return _pipeline_response(
            run,
            dry_run=False,
            retries_used=production["retries_used"],
            deduplicated=False,
            webhook_dispatched=True,
            dispatch_status="sent",
        )
    except Exception as exc:
        log.error(
            "production_stage job_id=%s stage=webhook event=failed error_type=%s",
            job_id,
            type(exc).__name__,
        )
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            run.video_url = production["media_url"]
            run.status = "failed"
            db.commit()
        raise


def _run_production_job(job_id: int) -> None:
    with Session() as db:
        job = db.get(ProductionJob, job_id)
        if not job:
            log.error("Production job %s was not found", job_id)
            return
        niche = job.niche
        platform = job.platform
        post_type = job.post_type
        genre = job.genre
        visual_style = job.visual_style
        animation_mode = job.animation_mode
        style_anchor = job.style_anchor
        format_length = job.format_length
        narrative_mode = job.narrative_mode
        series_id = job.series_id
        episode_number = job.episode_number
        world_consistency = job.world_consistency
        caption = job.caption
        hashtags = list(job.hashtags or [])
        language = job.language
        dry_run = job.dry_run
        idempotency_key = job.idempotency_key
        tenant_id = job.tenant_id
        target_account_ids = list(job.target_account_ids or [])
        publish_at = job.publish_at
        if not style_anchor:
            style_anchor = media_pipeline.visual_continuity_anchor(niche, visual_style, genre)
            job.style_anchor = style_anchor
            db.commit()
    episode_summaries = _episode_summaries(tenant_id, series_id, episode_number)

    current_stage = {"name": "researching"}
    agent_trace = production_pipeline.initial_agent_trace()
    agent_trace_by_id = {entry["agent_id"]: entry for entry in agent_trace}
    agent_started_at = {}

    def update_agent_trace(
        agent_id: str,
        status: str,
        latency_ms: int | None = None,
        detail: str | None = None,
    ) -> None:
        entry = agent_trace_by_id.get(agent_id)
        if entry is None:
            log.error("production_job job_id=%s unknown_agent_id=%s", job_id, agent_id)
            return
        entry["status"] = status
        if latency_ms is not None:
            entry["latency_ms"] = max(0, int(latency_ms))
        if detail:
            entry["detail"] = detail
            if detail.startswith("visual_fallback:"):
                entry["visual_fallback"] = True
        if status == "running":
            agent_started_at[agent_id] = time.monotonic()
        else:
            agent_started_at.pop(agent_id, None)
        _update_production_job(
            job_id,
            result_json={"agent_trace": [dict(item) for item in agent_trace]},
        )

    def finish_unstarted_agents(detail: str) -> None:
        for item in agent_trace:
            if item["status"] == "pending":
                update_agent_trace(item["agent_id"], "skipped", detail=detail)

    def mark_progress(event: str, *, status: str | None = None) -> None:
        stage_name, separator, event_name = event.rpartition("_")
        if not separator:
            stage_name, event_name = event, "start"
        current_stage["name"] = stage_name
        if stage_name == "webhook":
            log.info(
                "production_stage job_id=%s stage=%s event=%s timeout_seconds=%s",
                job_id,
                stage_name,
                event_name,
                agents.N8N_TIMEOUT.read,
            )
            agent_id = "publish_dispatcher"
            if event_name == "start":
                update_agent_trace(agent_id, "running")
            elif event_name == "done":
                started = agent_started_at.get(agent_id)
                elapsed = round((time.monotonic() - started) * 1000) if started is not None else 0
                update_agent_trace(agent_id, "completed", elapsed)
        else:
            log.info(
                "production_stage job_id=%s stage=%s event=%s",
                job_id,
                stage_name,
                event_name,
            )
        updates = {"current_stage": "ffmpeg" if stage_name == "caption_sync" else stage_name}
        if status:
            updates["status"] = status
        _update_production_job(job_id, **updates)

    def mark_pipeline_stage(status: str) -> None:
        current_stage["name"] = (
            "tts" if status == "rendering" and not dry_run
            else "scripting" if status in {"rendering", "simulating_media"}
            else status
        )
        log.info("production_stage job_id=%s stage=%s event=start", job_id, status)
        _update_production_job(job_id, status=status, current_stage=current_stage["name"])

    def mark_production_progress(event: str) -> None:
        stage_name = event.rpartition("_")[0]
        media_stages = {
            "tts", "visuals", "caption_sync", "ffmpeg", "upload",
            "image_generation", "image_composite", "image_upload",
        }
        mark_progress(event, status="rendering" if stage_name in media_stages else None)

    try:
        production = production_pipeline.run_production(
            niche,
            platform,
            dry_run=dry_run,
            language=language,
            post_type=post_type,
            genre=genre,
            visual_style=visual_style,
            animation_mode=animation_mode,
            style_anchor=style_anchor,
            format_length=format_length,
            narrative_mode=narrative_mode,
            episode_summaries=episode_summaries,
            series_id=series_id,
            episode_number=episode_number,
            world_consistency=world_consistency,
            caption=caption,
            hashtags=hashtags,
            on_stage=mark_pipeline_stage,
            hook_scorer=_score_hook,
            on_step=mark_production_progress,
            on_agent=update_agent_trace,
        )
        for production_agent in production.get("agent_trace", []):
            if (
                isinstance(production_agent, dict)
                and production_agent.get("hook_quality_warning") is True
            ):
                job_agent = agent_trace_by_id.get(production_agent.get("agent_id"))
                if job_agent is not None:
                    job_agent["hook_quality_warning"] = True
        result = {
            "selected_topic": production["selected_topic"],
            "angle_summary": production["angle_summary"],
            "research": production["research"],
            "hook_score": production["hook_score"],
            "retries_used": production["retries_used"],
            "media": production["media"],
            "media_url": production["media_url"],
            "video_provider": production.get("video_provider"),
            "scene_video_providers": production.get("scene_video_providers", []),
            "provider_errors": production.get("provider_errors", []),
            "post_type": post_type,
            "genre": genre,
            "visual_style": visual_style,
            "animation_mode": animation_mode,
            "style_preset": production.get("style_preset", visual_style),
            "style_anchor": production.get("style_anchor", style_anchor),
            "scenes": production.get("scenes", []),
            "format_length": format_length,
            "narrative_mode": narrative_mode,
            "series_id": series_id,
            "episode_number": episode_number,
            "world_consistency": world_consistency,
            "scripting_diagnostics": production.get("scripting_diagnostics", []),
            "caption": production["script"].get("caption"),
            "hashtags": production["script"].get("hashtags", []),
            "prior_episode_summaries": episode_summaries,
        }
        handoff = (
            {
                "dispatch_status": "skipped",
                "dispatch_reason": "Dry-run is enabled; no pipeline run or Activepieces request was created.",
            }
            if dry_run
            else _handoff_produced_video(
                job_id=job_id,
                tenant_id=tenant_id,
                idempotency_key=idempotency_key,
                target_account_ids=target_account_ids,
                platform=platform,
                publish_at=publish_at,
                production=production,
                on_step=lambda event: mark_progress(event, status="rendering"),
            )
        )
        if dry_run:
            update_agent_trace(
                "publish_dispatcher",
                "skipped",
                detail="Dry-run is enabled; publishing was not attempted",
            )
        elif agent_trace_by_id["publish_dispatcher"]["status"] == "pending":
            update_agent_trace(
                "publish_dispatcher",
                "skipped",
                detail=handoff.get("dispatch_reason") or "No publish dispatch was performed",
            )
        update_agent_trace(
            "analytics_tracker",
            "skipped",
            detail="No verified platform analytics were returned",
        )
        result["handoff"] = handoff
        result["agent_trace"] = [dict(item) for item in agent_trace]
        _update_production_job(
            job_id,
            status="completed",
            current_stage="completed",
            selected_topic=production["selected_topic"],
            angle_summary=production["angle_summary"],
            script_json=production["script"],
            media_url=production["media_url"],
            result_json=result,
            error_message=None,
        )
    except production_pipeline.HookValidationError as exc:
        log.warning(
            "production_job job_id=%s stage=scripting event=hook_failed "
            "hook_score=%s minimum_score=%s warning_floor=%s",
            job_id,
            exc.hook_score,
            exc.minimum_score,
            exc.warning_floor,
        )
        finish_unstarted_agents("Not reached because hook quality validation failed")
        _update_production_job(
            job_id,
            status="hook_failed",
            current_stage="failed",
            error_message=f"scripting failed: {str(exc)}",
            result_json={
                "hook_score": exc.hook_score,
                "minimum_score": exc.minimum_score,
                "warning_floor": exc.warning_floor,
                "retries_used": exc.retries_used,
                "agent_trace": [dict(item) for item in agent_trace],
            },
        )
    except Exception as exc:
        stage = getattr(exc, "stage", None) or current_stage["name"]
        scripting_diagnostics = getattr(exc, "scripting_diagnostics", None)
        trace_error_detail = f"{stage} stage failed"
        if stage == "scripting":
            if not isinstance(scripting_diagnostics, list) or not scripting_diagnostics:
                scripting_diagnostics = [agents.scripting_error_details(exc)]
            diagnostic_json = json.dumps(scripting_diagnostics, ensure_ascii=False)
            error_message = f"scripting failed: {diagnostic_json}"
            trace_error_detail = f"Scripting failed: {diagnostic_json[:1200]}"
            log.error(
                "production_job job_id=%s stage=%s event=failed diagnostics=%s",
                job_id,
                stage,
                diagnostic_json,
            )
        elif (
            isinstance(exc, TimeoutError)
            or "timeout" in type(exc).__name__.lower()
            or isinstance(exc, agents.AgentError) and exc.status == 504
        ):
            error_message = f"{stage} timed out"
        elif isinstance(exc, agents.AgentError):
            error_message = f"{stage} failed (HTTP {exc.status})"
        elif isinstance(
            exc,
            (
                media_pipeline.MediaPipelineError,
                production_pipeline.ProductionError,
                storage_pipeline.StorageError,
            ),
        ):
            detail = str(exc).strip()
            error_message = (
                detail
                if detail.lower().startswith(f"{stage.lower()} ")
                else f"{stage} failed: {detail}"
            )[:240]
        else:
            error_message = f"{stage} failed ({type(exc).__name__})"
        log.error(
            "production_job job_id=%s stage=%s event=failed error_type=%s",
            job_id,
            stage,
            type(exc).__name__,
        )
        for item in agent_trace:
            if item["status"] == "running":
                started = agent_started_at.get(item["agent_id"])
                elapsed = round((time.monotonic() - started) * 1000) if started is not None else item["latency_ms"]
                update_agent_trace(
                    item["agent_id"],
                    "failed",
                    elapsed,
                    trace_error_detail,
                )
            elif item["status"] == "pending":
                update_agent_trace(
                    item["agent_id"],
                    "skipped",
                    detail=f"Not reached because {stage} failed",
                )
        _update_production_job(
            job_id,
            status="failed",
            current_stage="failed",
            error_message=error_message,
            result_json={
                "agent_trace": [dict(item) for item in agent_trace],
                "animation_mode": animation_mode,
                "visual_style": visual_style,
                "style_preset": visual_style,
                "style_anchor": style_anchor,
                **(
                    {"scripting_diagnostics": scripting_diagnostics}
                    if stage == "scripting"
                    else {}
                ),
                **(
                    {"scenes": exc.scenes}
                    if isinstance(exc, media_pipeline.MediaPipelineError)
                    and isinstance(exc.scenes, list)
                    else {}
                ),
                **(
                    {"provider_errors": exc.provider_errors}
                    if isinstance(exc, media_pipeline.MediaPipelineError)
                    and isinstance(exc.provider_errors, list)
                    else {}
                ),
            },
        )


def _activepieces_payload(
    *,
    content_item_id: int,
    idempotency_key: str,
    topic_hash: str,
    platform: str,
    script: dict,
    media_url: str,
    publish_at: datetime | None,
    dry_run: bool,
    hook_score: int,
    target_accounts: list[dict] | None = None,
    post_type: str = "video",
    genre: str = "auto",
    visual_style: str = "real_cinematic",
    format_length: str = "short",
    narrative_mode: str = "single",
    series_id: str | None = None,
    episode_number: int | None = None,
    world_consistency: str | None = None,
) -> dict:
    title = script["title"][:300]
    payload = {
        "content_item_id": content_item_id,
        "idempotency_key": idempotency_key,
        "topic_hash": topic_hash,
        "title": title,
        "description": script["description"],
        "hashtags": script["hashtags"],
        "media_url": media_url,
        "platform": platform,
        "publish_at": _iso_utc(publish_at),
        "pinned_comment": script["pinned_comment"],
        "status": "pending" if hook_score >= 70 else "hook_failed",
        "hook_score": hook_score,
        "dry_run": dry_run,
        "video_url": media_url,
        "external_post_id": None,
        "script": script,
        "post_type": post_type,
        "genre": genre,
        "visual_style": visual_style,
        "format_length": format_length,
        "narrative_mode": narrative_mode,
        "series_id": series_id,
        "episode_number": episode_number,
        "world_consistency": world_consistency,
        "caption": script.get("caption", ""),
        "hashtags": script.get("hashtags", []),
    }
    if target_accounts:
        payload["target_accounts"] = target_accounts
    return payload


def _render_pipeline_background(
    *,
    run_id: int,
    content_item_id: int,
    idempotency_key: str,
    topic_hash: str,
    platform: str,
    script: dict,
    publish_at: datetime | None,
    dry_run: bool,
    hook_score: int,
    webhook_url: str,
) -> None:
    try:
        rendered = media_pipeline.render_script(script)
    except media_pipeline.MediaPipelineError as exc:
        log.error("Pipeline run %s media rendering failed: %s", run_id, exc)
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            if run:
                run.status = "failed"
                db.commit()
        return
    except Exception:
        log.exception("Pipeline run %s media renderer crashed", run_id)
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            if run:
                run.status = "failed"
                db.commit()
        return
    media_url = rendered.get("media_url")
    if not isinstance(media_url, str) or not media_url.startswith("https://"):
        log.warning("Pipeline run %s renderer did not return a public HTTPS media URL", run_id)
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            if run:
                run.status = "pending"
                db.commit()
        return

    payload = _activepieces_payload(
        content_item_id=content_item_id,
        idempotency_key=idempotency_key,
        topic_hash=topic_hash,
        platform=platform,
        script=script,
        media_url=media_url,
        publish_at=publish_at,
        dry_run=dry_run,
        hook_score=hook_score,
    )
    try:
        result = agents.send_to_activepieces(payload, webhook_url) if webhook_url else {}
        if not isinstance(result, dict):
            result = {}
        video_url = result.get("video_url")
        external_post_id = result.get("external_post_id")
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            if not run:
                return
            run.video_url = video_url if isinstance(video_url, str) else media_url
            run.external_post_id = external_post_id if isinstance(external_post_id, str) else None
            reported_status = result.get("status")
            if reported_status in {"posted", "failed", "hook_failed"}:
                run.status = reported_status
            elif webhook_url:
                run.status = "dispatched"
            else:
                run.status = "rendered"
            db.commit()
    except agents.AgentError as exc:
        log.error("Pipeline run %s webhook failed: %s", run_id, exc)
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            if run:
                run.video_url = media_url
                run.status = "failed"
                db.commit()


def _iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _naive_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _schedule_next_run(schedule: dict, *, now: datetime | None = None) -> datetime | None:
    current = now or utcnow()
    current_utc = current.replace(tzinfo=timezone.utc) if current.tzinfo is None else current.astimezone(timezone.utc)
    mode = schedule.get("mode", "manual")
    if mode == "manual":
        return None
    if mode == "queue":
        return current_utc.replace(tzinfo=None)
    if schedule.get("run_at_iso"):
        try:
            scheduled = datetime.fromisoformat(str(schedule["run_at_iso"]).replace("Z", "+00:00"))
        except ValueError as exc:
            raise HTTPException(422, "run_at_iso must be a valid ISO 8601 timestamp") from exc
        zone = ZoneInfo(schedule["timezone"])
        if scheduled.tzinfo is None:
            scheduled = scheduled.replace(tzinfo=zone)
        scheduled = scheduled.astimezone(timezone.utc)
        if scheduled <= current_utc:
            raise HTTPException(422, "run_at_iso must be in the future")
        return scheduled.replace(tzinfo=None)

    zone = ZoneInfo(schedule["timezone"])
    slots = schedule.get("slots") or []
    local_current = current_utc.astimezone(zone)
    for day_offset in range(9):
        date = (local_current + timedelta(days=day_offset)).date()
        for slot in sorted(slots):
            hour, minute = (int(part) for part in slot.split(":"))
            local_candidate = datetime.combine(
                date,
                datetime_time(hour, minute),
                tzinfo=zone,
            )
            candidate = local_candidate.astimezone(timezone.utc)
            if candidate <= current_utc:
                continue
            jitter = int(schedule.get("jitter_minutes") or 0)
            if jitter:
                candidate += timedelta(minutes=secrets.randbelow(jitter + 1))
            return candidate.replace(tzinfo=None)
    raise HTTPException(422, "No future slot was found in the next eight days")


def _validate_selected_accounts(tenant_id: str, target_account_ids: list[int]) -> None:
    with Session() as db:
        selected = db.scalars(select(ConnectedAccount).where(
            ConnectedAccount.tenant_id == tenant_id,
            ConnectedAccount.id.in_(target_account_ids) if target_account_ids else text("1=0"),
        )).all()
    if len(selected) != len(target_account_ids):
        raise HTTPException(404, "One or more selected connected accounts were not found")
    if any(_account_status(account) != "connected" for account in selected):
        raise HTTPException(409, "Reconnect expired accounts before selecting them")


def _create_scheduled_post(
    data: AutoProduceInput,
    *,
    tenant_id: str,
    idempotency_key: str,
) -> tuple[ScheduledPost, bool]:
    _validate_selected_accounts(tenant_id, data.target_account_ids)
    schedule = data.schedule.model_dump(mode="json")
    next_run_at = _schedule_next_run(schedule)
    payload = data.model_dump(mode="json", exclude={"schedule"})
    payload["idempotency_key"] = idempotency_key
    with Session() as db:
        existing = db.scalar(select(ScheduledPost).where(
            ScheduledPost.tenant_id == tenant_id,
            ScheduledPost.idempotency_key == idempotency_key,
        ))
        if existing:
            return existing, True
        post = ScheduledPost(
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            schedule_json=schedule,
            payload_json=payload,
            status="queued" if schedule["mode"] == "queue" else "scheduled",
            next_run_at=next_run_at,
        )
        db.add(post)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = db.scalar(select(ScheduledPost).where(
                ScheduledPost.tenant_id == tenant_id,
                ScheduledPost.idempotency_key == idempotency_key,
            ))
            if not existing:
                raise
            return existing, True
        db.refresh(post)
        return post, False


def _create_scheduled_post_batch(
    entries: list[tuple[AutoProduceInput, str]],
    *,
    tenant_id: str,
) -> tuple[list[ScheduledPost], int]:
    if not entries:
        return [], 0
    _validate_selected_accounts(tenant_id, entries[0][0].target_account_ids)
    idempotency_keys = [key for _, key in entries]
    with Session() as db:
        existing = db.scalars(select(ScheduledPost).where(
            ScheduledPost.tenant_id == tenant_id,
            ScheduledPost.idempotency_key.in_(idempotency_keys),
        )).all()
        posts_by_key = {post.idempotency_key: post for post in existing}
        pending = []
        for data, idempotency_key in entries:
            if idempotency_key in posts_by_key:
                continue
            schedule = data.schedule.model_dump(mode="json")
            pending.append(ScheduledPost(
                tenant_id=tenant_id,
                idempotency_key=idempotency_key,
                schedule_json=schedule,
                payload_json={
                    **data.model_dump(mode="json", exclude={"schedule"}),
                    "idempotency_key": idempotency_key,
                },
                status="queued" if schedule["mode"] == "queue" else "scheduled",
                next_run_at=_schedule_next_run(schedule).replace(tzinfo=None),
            ))
        if pending:
            db.add_all(pending)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                existing = db.scalars(select(ScheduledPost).where(
                    ScheduledPost.tenant_id == tenant_id,
                    ScheduledPost.idempotency_key.in_(idempotency_keys),
                )).all()
                posts_by_key = {post.idempotency_key: post for post in existing}
                retry = []
                for data, idempotency_key in entries:
                    if idempotency_key in posts_by_key:
                        continue
                    schedule = data.schedule.model_dump(mode="json")
                    retry.append(ScheduledPost(
                        tenant_id=tenant_id,
                        idempotency_key=idempotency_key,
                        schedule_json=schedule,
                        payload_json={
                            **data.model_dump(mode="json", exclude={"schedule"}),
                            "idempotency_key": idempotency_key,
                        },
                        status="queued" if schedule["mode"] == "queue" else "scheduled",
                        next_run_at=_schedule_next_run(schedule).replace(tzinfo=None),
                    ))
                if retry:
                    db.add_all(retry)
                    db.commit()
        posts = db.scalars(select(ScheduledPost).where(
            ScheduledPost.tenant_id == tenant_id,
            ScheduledPost.idempotency_key.in_(idempotency_keys),
        )).all()
        posts_by_key = {post.idempotency_key: post for post in posts}
        ordered_posts = [posts_by_key[key] for key in idempotency_keys]
    return ordered_posts, len({post.idempotency_key for post in existing})


def _queue_production_job(
    data: AutoProduceInput,
    *,
    tenant_id: str,
    idempotency_key: str,
) -> tuple[int, bool]:
    with Session() as db:
        existing = db.scalar(select(ProductionJob).where(
            ProductionJob.tenant_id == tenant_id,
            ProductionJob.idempotency_key == idempotency_key,
        ))
        if existing:
            return existing.id, True
        job = ProductionJob(
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            target_account_ids=sorted(set(data.target_account_ids)),
            niche=" ".join(normalize_text(data.niche).split()),
            platform=data.platform,
            post_type=data.post_type,
            genre=data.genre,
            visual_style=data.visual_style,
            animation_mode=data.animation_mode,
            style_anchor=media_pipeline.visual_continuity_anchor(
                " ".join(normalize_text(data.niche).split()),
                data.visual_style,
                data.genre,
            ),
            format_length=data.format_length,
            narrative_mode=data.narrative_mode,
            series_id=data.series_id,
            episode_number=data.episode_number,
            world_consistency=data.world_consistency,
            caption=data.caption,
            hashtags=data.hashtags,
            language=data.language or media_pipeline.default_language(),
            dry_run=data.dry_run,
            status="queued",
            current_stage="researching",
            stage_updated_at=utcnow(),
            publish_at=_naive_utc(data.publish_at),
            result_json={"agent_trace": production_pipeline.initial_agent_trace()},
        )
        db.add(job)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = db.scalar(select(ProductionJob).where(
                ProductionJob.tenant_id == tenant_id,
                ProductionJob.idempotency_key == idempotency_key,
            ))
            if not existing:
                raise
            return existing.id, True
        db.refresh(job)
        return job.id, False


def _claim_due_scheduled_posts(*, tenant_id: str | None = None, limit: int = 10) -> list[int]:
    current = utcnow()
    claimed = []
    with Session.begin() as db:
        statement = (
            select(ScheduledPost)
            .where(
                ScheduledPost.status.in_(("scheduled", "queued")),
                ScheduledPost.next_run_at.is_not(None),
                ScheduledPost.next_run_at <= current,
            )
            .order_by(ScheduledPost.next_run_at, ScheduledPost.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        if tenant_id is not None:
            statement = statement.where(ScheduledPost.tenant_id == tenant_id)
        posts = db.scalars(statement).all()
        for post in posts:
            occurrence = _iso_utc(post.next_run_at) or str(post.id)
            digest = hashlib.sha256(f"{post.idempotency_key}:{occurrence}".encode("utf-8")).hexdigest()
            occurrence_key = f"schedule-{post.id}-{digest}"
            result = db.execute(
                update(ScheduledPost)
                .where(
                    ScheduledPost.id == post.id,
                    ScheduledPost.status == post.status,
                    ScheduledPost.next_run_at == post.next_run_at,
                )
                .values(
                    status="running",
                    active_idempotency_key=occurrence_key,
                    updated_at=current,
                )
            )
            if result.rowcount == 1:
                claimed.append(post.id)
    return claimed


def _execute_scheduled_post(scheduled_post_id: int) -> None:
    with Session() as db:
        post = db.get(ScheduledPost, scheduled_post_id)
        if not post or post.status != "running" or not post.active_idempotency_key:
            return
        tenant_id = post.tenant_id
        payload = dict(post.payload_json or {})
        schedule = dict(post.schedule_json or {})
        occurrence_key = post.active_idempotency_key
    job_id = None
    job_status = "failed"
    error = None
    try:
        data = AutoProduceInput.model_validate(payload)
        if not data.dry_run:
            missing = _production_missing(platform=data.platform, post_type=data.post_type)
            if missing:
                raise RuntimeError("Scheduled production is not configured: " + ", ".join(
                    item["component"] for item in missing
                ))
        _validate_selected_accounts(tenant_id, data.target_account_ids)
        job_id, deduplicated = _queue_production_job(
            data,
            tenant_id=tenant_id,
            idempotency_key=occurrence_key,
        )
        with Session() as db:
            current_job = db.get(ProductionJob, job_id)
            already_terminal = bool(current_job and current_job.status in PRODUCTION_TERMINAL_STATUSES)
        if not deduplicated or not already_terminal:
            _run_production_job(job_id)
        with Session() as db:
            current_job = db.get(ProductionJob, job_id)
            job_status = current_job.status if current_job else "failed"
            error = current_job.error_message if current_job else "Scheduled production job disappeared"
    except Exception as exc:
        error = str(exc)[:500] or type(exc).__name__
        log.error(
            "scheduled_post id=%s event=failed error_type=%s",
            scheduled_post_id,
            type(exc).__name__,
        )

    recurring = schedule.get("mode") == "cron" and bool(schedule.get("slots"))
    try:
        next_run = _schedule_next_run(schedule) if recurring else None
    except HTTPException as exc:
        next_run = None
        error = error or str(exc.detail)
    final_status = "scheduled" if next_run else "completed" if job_status == "completed" else "failed"
    with Session.begin() as db:
        post = db.get(ScheduledPost, scheduled_post_id)
        if not post or post.status != "running" or post.active_idempotency_key != occurrence_key:
            return
        post.status = final_status
        post.next_run_at = next_run
        post.last_run_at = utcnow()
        post.last_job_id = job_id
        post.last_job_status = job_status if job_id else None
        post.last_error = error
        post.active_idempotency_key = None
        post.updated_at = utcnow()


async def _scheduled_post_runner() -> None:
    active_tasks: set[asyncio.Task] = set()
    while True:
        try:
            due_ids = await asyncio.to_thread(_claim_due_scheduled_posts, limit=10)
            for post_id in due_ids:
                task = asyncio.create_task(asyncio.to_thread(_execute_scheduled_post, post_id))
                active_tasks.add(task)
                task.add_done_callback(active_tasks.discard)
        except Exception as exc:
            log.error("scheduled_post_runner event=error error_type=%s", type(exc).__name__)
        await asyncio.sleep(15)


def run_dict(r: AgentRun) -> dict:
    return {
        "id": r.id, "agent_name": r.agent_name, "status": r.status,
        "input_payload": r.input_payload, "output_result": r.output_result,
        "latency_ms": r.latency_ms, "error_message": r.error_message,
        "created_at": r.created_at.isoformat() + "Z",
    }


def item_dict(c: ContentItem) -> dict:
    return {
        "id": c.id, "title": c.title, "platform": c.platform, "script_json": c.script_json,
        "status": c.status, "created_at": c.created_at.isoformat() + "Z",
    }


@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        log.exception("Health check: database unreachable")
        return JSONResponse({"status": "error", "database": "disconnected"}, status_code=503)
    return {"status": "ok", "database": "connected"}


@app.get("/integrations")
@app.get("/integrations/accounts")
def list_integrations(tenant_id: str = Depends(require_token)):
    return _integrations_response(tenant_id)


@app.get("/integrations/{platform}/connect")
def start_integration_connect(platform: str, tenant_id: str = Depends(require_token)):
    config = _oauth_config(platform)
    state = secrets.token_urlsafe(32)
    with Session.begin() as db:
        db.query(OAuthState).filter(
            OAuthState.tenant_id == tenant_id,
            OAuthState.created_at < utcnow() - timedelta(minutes=10),
        ).delete(synchronize_session=False)
        db.add(OAuthState(
            state_hash=hashlib.sha256(state.encode("utf-8")).hexdigest(),
            tenant_id=tenant_id,
            platform=platform,
        ))
    params = {
        "client_id": config["client_id"],
        "redirect_uri": config["redirect_uri"],
        "response_type": "code",
        "scope": config["scopes"],
        "state": state,
    }
    if platform == "youtube":
        params.update({"access_type": "offline", "prompt": "consent"})
    authorization_url = f'{config["authorize_url"]}?{urlencode(params)}'
    return {"authorization_url": authorization_url}


@app.get("/integrations/{platform}/callback")
def finish_integration_connect(
    platform: str,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    frontend = os.getenv("FRONTEND_BASE_URL", "http://localhost:5173").strip().rstrip("/")
    if not state:
        return RedirectResponse(f"{frontend}/?integration_result=invalid_state#studio-integrations", status_code=303)
    state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
    with Session.begin() as db:
        oauth_state = db.scalar(select(OAuthState).where(
            OAuthState.state_hash == state_hash,
            OAuthState.platform == platform,
            OAuthState.created_at >= utcnow() - timedelta(minutes=10),
        ))
        if not oauth_state:
            return RedirectResponse(f"{frontend}/?integration_result=invalid_state#studio-integrations", status_code=303)
        tenant_id = oauth_state.tenant_id
        db.delete(oauth_state)
    if error or not code:
        result = "cancelled"
    else:
        try:
            config = _oauth_config(platform)
            token_data = _oauth_token_data(platform, config, code=code)
            access_token = token_data["access_token"]
            external_id, handle = _oauth_account_profile(platform, access_token)
            expires_in = token_data.get("expires_in")
            expires_at = utcnow() + timedelta(seconds=max(1, int(expires_in))) if expires_in else None
            refresh_token = token_data.get("refresh_token")
            scope = token_data.get("scope")
            with Session.begin() as db:
                account = db.scalar(select(ConnectedAccount).where(
                    ConnectedAccount.tenant_id == tenant_id,
                    ConnectedAccount.platform == platform,
                    ConnectedAccount.external_account_id == external_id,
                ))
                if account is None:
                    account = ConnectedAccount(
                        tenant_id=tenant_id,
                        platform=platform,
                        external_account_id=external_id,
                        handle=handle,
                        access_token_ciphertext=_encrypt_oauth_token(access_token),
                    )
                    db.add(account)
                account.handle = handle
                account.access_token_ciphertext = _encrypt_oauth_token(access_token)
                if isinstance(refresh_token, str) and refresh_token:
                    account.refresh_token_ciphertext = _encrypt_oauth_token(refresh_token)
                if isinstance(scope, str):
                    account.scope = scope
                account.expires_at = expires_at
                account.updated_at = utcnow()
            result = "connected"
        except (httpx.HTTPError, RuntimeError, ValueError, TypeError) as exc:
            log.warning("OAuth callback failed platform=%s error_type=%s", platform, type(exc).__name__)
            result = "provider_error"
        except HTTPException as exc:
            log.warning("OAuth callback configuration failed platform=%s status=%s", platform, exc.status_code)
            result = "configuration_error"
    return RedirectResponse(f"{frontend}/?integration_result={result}#studio-integrations", status_code=303)


@app.post("/integrations/{platform}/accounts/{account_id}/refresh")
def refresh_connected_account(
    platform: str,
    account_id: int,
    tenant_id: str = Depends(require_token),
):
    with Session() as db:
        account = db.scalar(select(ConnectedAccount).where(
            ConnectedAccount.id == account_id,
            ConnectedAccount.platform == platform,
            ConnectedAccount.tenant_id == tenant_id,
        ))
        if not account:
            raise HTTPException(404, "Connected account not found")
        account_id_value = account.id
        encrypted_access = account.access_token_ciphertext
        encrypted_refresh = account.refresh_token_ciphertext
        external_id = account.external_account_id
    config = _oauth_config(platform)
    try:
        if platform in {"instagram", "facebook"}:
            old_access = _decrypt_oauth_token(encrypted_access)
            token_data = _oauth_token_data(platform, config, refresh_token=old_access)
        else:
            if not encrypted_refresh:
                raise HTTPException(409, "Provider did not issue a refresh token; reconnect this account")
            refresh_token = _decrypt_oauth_token(encrypted_refresh)
            token_data = _oauth_token_data(platform, config, refresh_token=refresh_token)
        access_token = token_data["access_token"]
        refreshed_external_id, refreshed_handle = _oauth_account_profile(platform, access_token)
        if refreshed_external_id != external_id:
            raise HTTPException(502, "Provider account identity changed; reconnect this account")
        returned_refresh = token_data.get("refresh_token")
        expires_in = token_data.get("expires_in")
        with Session.begin() as db:
            account = db.scalar(select(ConnectedAccount).where(
                ConnectedAccount.id == account_id_value,
                ConnectedAccount.tenant_id == tenant_id,
            ))
            if not account:
                raise HTTPException(404, "Connected account not found")
            account.handle = refreshed_handle
            account.access_token_ciphertext = _encrypt_oauth_token(access_token)
            if isinstance(returned_refresh, str) and returned_refresh:
                account.refresh_token_ciphertext = _encrypt_oauth_token(returned_refresh)
            if expires_in:
                account.expires_at = utcnow() + timedelta(seconds=max(1, int(expires_in)))
            account.updated_at = utcnow()
            result = _connected_account_dict(account)
    except HTTPException:
        raise
    except (httpx.HTTPError, RuntimeError, ValueError, TypeError) as exc:
        log.warning("OAuth refresh failed platform=%s account_id=%s error_type=%s", platform, account_id, type(exc).__name__)
        raise HTTPException(502, "Provider token refresh failed; reconnect this account") from exc
    return {"account": result}


@app.delete("/integrations/{platform}/accounts/{account_id}")
def disconnect_connected_account(
    platform: str,
    account_id: int,
    tenant_id: str = Depends(require_token),
):
    with Session.begin() as db:
        account = db.scalar(select(ConnectedAccount).where(
            ConnectedAccount.id == account_id,
            ConnectedAccount.platform == platform,
            ConnectedAccount.tenant_id == tenant_id,
        ))
        if not account:
            raise HTTPException(404, "Connected account not found")
        db.delete(account)
    return {"disconnected": True}


@app.post("/pipeline/auto-produce", dependencies=[Depends(require_token)])
def auto_produce(data: AutoProduceInput, background_tasks: BackgroundTasks, tenant_id: str = Depends(require_token)):
    niche = " ".join(normalize_text(data.niche).split())
    if not niche:
        raise HTTPException(422, "niche is required")
    idempotency_key = data.idempotency_key
    if idempotency_key is not None and not idempotency_key:
        raise HTTPException(422, "idempotency_key must not be empty")
    idempotency_key = idempotency_key or f"auto-{uuid4().hex}"
    language = data.language or media_pipeline.default_language()
    if len(set(data.target_account_ids)) != len(data.target_account_ids):
        raise HTTPException(422, "target_account_ids must not contain duplicates")

    if data.schedule.mode != "manual":
        scheduled_post, deduplicated = _create_scheduled_post(
            data,
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
        )
        return {
            "scheduled_post": _scheduled_post_dict(scheduled_post),
            "deduplicated": deduplicated,
        }

    if not data.dry_run:
        missing = _production_missing(platform=data.platform, post_type=data.post_type)
        if missing:
            return JSONResponse(
                {
                    "detail": "Auto-production is not ready; configure one option for each missing component.",
                    "missing": missing,
                },
                status_code=503,
            )

    _validate_selected_accounts(tenant_id, sorted(set(data.target_account_ids)))
    job_id, deduplicated = _queue_production_job(
        data.model_copy(update={"language": language, "niche": niche}),
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
    )
    if not deduplicated:
        background_tasks.add_task(_run_production_job, job_id)
    with Session() as db:
        job = db.get(ProductionJob, job_id)
        return {"job": _production_job_dict(job, deduplicated=deduplicated)}


@app.get("/pipeline/auto-produce", dependencies=[Depends(require_token)])
def list_auto_production_jobs(limit: int = Query(default=25, ge=1, le=100), tenant_id: str = Depends(require_token)):
    with Session() as db:
        jobs = db.scalars(
            select(ProductionJob)
            .where(ProductionJob.tenant_id == tenant_id)
            .order_by(ProductionJob.created_at.desc(), ProductionJob.id.desc())
            .limit(limit)
        ).all()
        return {
            "jobs": [_production_job_dict(job) for job in jobs],
            "totals": _production_metrics(db, tenant_id),
        }


@app.post("/pipeline/scheduled-posts", dependencies=[Depends(require_token)])
def create_scheduled_post(data: AutoProduceInput, tenant_id: str = Depends(require_token)):
    if data.schedule.mode == "manual":
        raise HTTPException(422, "Scheduled posts require a cron or queue schedule")
    idempotency_key = data.idempotency_key or f"schedule-{uuid4().hex}"
    post, deduplicated = _create_scheduled_post(
        data,
        tenant_id=tenant_id,
        idempotency_key=idempotency_key,
    )
    return {"scheduled_post": _scheduled_post_dict(post), "deduplicated": deduplicated}


@app.post("/schedule/generate-plan", dependencies=[Depends(require_token)])
def generate_schedule_plan(
    data: GenerateSchedulePlanInput,
    tenant_id: str = Depends(require_token),
):
    zone = ZoneInfo(data.timezone)
    start_date = data.start_date or datetime.now(zone).date()
    if data.end_date:
        if data.end_date < start_date:
            raise HTTPException(422, "end_date must be on or after start_date")
        days = (data.end_date - start_date).days + 1
        if days > 90:
            raise HTTPException(422, "date range must not exceed 90 days")
    else:
        days = data.days
    end_date = start_date + timedelta(days=days - 1)
    weekdays = data.days_of_week or ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    weekday_numbers = {
        "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
    }
    now_utc = datetime.now(timezone.utc)
    plan_entries = []
    selected_weekday_numbers = {weekday_numbers[day] for day in weekdays}
    selected_platforms = data.selected_platforms
    for selected_platform in selected_platforms:
        slot_index = 0
        current_date = start_date
        while current_date <= end_date:
            if current_date.weekday() in selected_weekday_numbers:
                for slot in sorted(data.slots):
                    hour, minute = (int(part) for part in slot.split(":"))
                    local_slot = datetime.combine(
                        current_date,
                        datetime_time(hour, minute),
                        tzinfo=zone,
                    )
                    slot_utc = local_slot.astimezone(timezone.utc)
                    if slot_utc <= now_utc:
                        continue
                    content_type = data.content_mix[slot_index % len(data.content_mix)]
                    slot_index += 1
                    slot_suffix = (
                        f"-{re.sub(r'[^a-z0-9]+', '-', selected_platform.casefold()).strip('-')}"
                        if len(selected_platforms) > 1 else ""
                    )
                    idempotency_key = (
                        f"planner-{slot_utc.strftime('%Y%m%dT%H%M%SZ')}{slot_suffix}"
                    )
                    post_data = AutoProduceInput(
                        niche=data.niche,
                        platform=selected_platform,
                        language=data.language,
                        dry_run=data.dry_run,
                        idempotency_key=idempotency_key,
                        target_account_ids=data.target_account_ids,
                        schedule=ScheduleInput(
                            mode="cron",
                            timezone=data.timezone,
                            run_at_iso=local_slot,
                        ),
                        post_type=content_type,
                        genre=data.genre,
                        visual_style=data.visual_style,
                        animation_mode=data.animation_mode,
                        format_length=data.format_length,
                    )
                    plan_entries.append((post_data, idempotency_key))
            current_date += timedelta(days=1)

    posts, deduplicated_count = _create_scheduled_post_batch(
        plan_entries,
        tenant_id=tenant_id,
    )
    scheduled_posts = [_scheduled_post_dict(post) for post in posts]
    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "days": days,
        "timezone": data.timezone,
        "total_posts": len(scheduled_posts),
        "deduplicated": deduplicated_count,
        "scheduled_posts": scheduled_posts,
    }


@app.get("/pipeline/scheduled-posts", dependencies=[Depends(require_token)])
def list_scheduled_posts(
    limit: int = Query(default=25, ge=1, le=100),
    tenant_id: str = Depends(require_token),
):
    with Session() as db:
        posts = db.scalars(
            select(ScheduledPost)
            .where(ScheduledPost.tenant_id == tenant_id)
            .order_by(ScheduledPost.next_run_at, ScheduledPost.id)
            .limit(limit)
        ).all()
    return {"scheduled_posts": [_scheduled_post_dict(post) for post in posts]}


@app.get("/pipeline/scheduled-posts/{scheduled_post_id}", dependencies=[Depends(require_token)])
def get_scheduled_post(scheduled_post_id: int, tenant_id: str = Depends(require_token)):
    with Session() as db:
        post = db.scalar(select(ScheduledPost).where(
            ScheduledPost.id == scheduled_post_id,
            ScheduledPost.tenant_id == tenant_id,
        ))
        if not post:
            raise HTTPException(404, "Scheduled post not found")
        return {"scheduled_post": _scheduled_post_dict(post)}


@app.post("/pipeline/scheduled-posts/{scheduled_post_id}/pause", dependencies=[Depends(require_token)])
def pause_scheduled_post(scheduled_post_id: int, tenant_id: str = Depends(require_token)):
    with Session.begin() as db:
        post = db.scalar(select(ScheduledPost).where(
            ScheduledPost.id == scheduled_post_id,
            ScheduledPost.tenant_id == tenant_id,
        ))
        if not post:
            raise HTTPException(404, "Scheduled post not found")
        if post.status not in {"scheduled", "queued"}:
            raise HTTPException(409, "Only queued or scheduled posts can be paused")
        post.status = "paused"
        post.updated_at = utcnow()
        result = _scheduled_post_dict(post)
    return {"scheduled_post": result}


@app.post("/pipeline/scheduled-posts/{scheduled_post_id}/resume", dependencies=[Depends(require_token)])
def resume_scheduled_post(scheduled_post_id: int, tenant_id: str = Depends(require_token)):
    with Session.begin() as db:
        post = db.scalar(select(ScheduledPost).where(
            ScheduledPost.id == scheduled_post_id,
            ScheduledPost.tenant_id == tenant_id,
        ))
        if not post:
            raise HTTPException(404, "Scheduled post not found")
        if post.status != "paused":
            raise HTTPException(409, "Only paused posts can be resumed")
        if post.next_run_at is None:
            raise HTTPException(409, "This scheduled post has no remaining run time")
        post.status = "queued" if post.schedule_json.get("mode") == "queue" else "scheduled"
        post.updated_at = utcnow()
        result = _scheduled_post_dict(post)
    return {"scheduled_post": result}


@app.delete("/pipeline/scheduled-posts/{scheduled_post_id}", dependencies=[Depends(require_token)])
def cancel_scheduled_post(scheduled_post_id: int, tenant_id: str = Depends(require_token)):
    with Session.begin() as db:
        post = db.scalar(select(ScheduledPost).where(
            ScheduledPost.id == scheduled_post_id,
            ScheduledPost.tenant_id == tenant_id,
        ))
        if not post:
            raise HTTPException(404, "Scheduled post not found")
        if post.status not in {"scheduled", "queued", "paused", "cancelled"}:
            raise HTTPException(409, "A running or completed post cannot be cancelled")
        post.status = "cancelled"
        post.next_run_at = None
        post.updated_at = utcnow()
        result = _scheduled_post_dict(post)
    return {"scheduled_post": result}


@app.post("/pipeline/scheduled-posts/run-due", dependencies=[Depends(require_token)])
def run_due_scheduled_posts(
    background_tasks: BackgroundTasks,
    limit: int = Query(default=10, ge=1, le=100),
    tenant_id: str = Depends(require_token),
):
    claimed_ids = _claim_due_scheduled_posts(tenant_id=tenant_id, limit=limit)
    for scheduled_post_id in claimed_ids:
        background_tasks.add_task(_execute_scheduled_post, scheduled_post_id)
    return {"claimed": len(claimed_ids), "scheduled_post_ids": claimed_ids}


@app.get("/pipeline/auto-produce/{job_id}", dependencies=[Depends(require_token)])
def get_auto_production_job(job_id: int, tenant_id: str = Depends(require_token)):
    with Session() as db:
        job = db.scalar(select(ProductionJob).where(
            ProductionJob.id == job_id,
            ProductionJob.tenant_id == tenant_id,
        ))
        if not job:
            raise HTTPException(404, "Auto-production job not found")
        return {"job": _production_job_dict(job)}


@app.patch("/pipeline/auto-produce/{job_id}/metrics", dependencies=[Depends(require_token)])
def patch_auto_production_metrics(job_id: int, data: ProductionMetricsPatch, tenant_id: str = Depends(require_token)):
    values = {
        key: value
        for key, value in data.model_dump(exclude_unset=True).items()
        if value is not None
    }
    if not values:
        raise HTTPException(422, "Provide at least one non-negative production metric")

    with Session() as db:
        job = db.scalar(select(ProductionJob).where(
            ProductionJob.id == job_id,
            ProductionJob.tenant_id == tenant_id,
        ))
        if not job:
            raise HTTPException(404, "Auto-production job not found")
        for key, value in values.items():
            setattr(job, key, value)
        job.updated_at = utcnow()
        db.commit()
        db.refresh(job)
        return {"job": _production_job_dict(job)}


@app.post("/pipeline/run", dependencies=[Depends(require_token)])
def run_pipeline(data: PipelineInput, background_tasks: BackgroundTasks, tenant_id: str = Depends(require_token)):
    topic = " ".join(normalize_text(data.topic).split())
    if not topic:
        raise HTTPException(422, "topic is required")
    idempotency_key = data.idempotency_key.strip()
    if not idempotency_key:
        raise HTTPException(422, "idempotency_key is required")
    topic_hash = _topic_hash(topic)

    with Session() as db:
        existing = _find_pipeline_duplicate(db, tenant_id, idempotency_key, topic_hash)
        if existing:
            return _pipeline_response(
                existing, dry_run=data.dry_run, retries_used=0,
                deduplicated=True, webhook_dispatched=False,
                dispatch_status="deduplicated",
                dispatch_reason="An existing run matched the idempotency key or normalized topic.",
            )

        run = PipelineRun(
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            topic_hash=topic_hash,
            platform=data.platform,
            status="pending",
        )
        db.add(run)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = _find_pipeline_duplicate(db, tenant_id, idempotency_key, topic_hash)
            if existing:
                return _pipeline_response(
                    existing, dry_run=data.dry_run, retries_used=0,
                    deduplicated=True, webhook_dispatched=False,
                    dispatch_status="deduplicated",
                    dispatch_reason="An existing run matched the idempotency key or normalized topic.",
                )
            raise
        db.refresh(run)
        run_id = run.id

    if not _enabled_platform(data.platform):
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            run.status = "failed"
            db.commit()
            return _pipeline_response(
                run, dry_run=data.dry_run, retries_used=0,
                deduplicated=False, webhook_dispatched=False,
                dispatch_status="skipped",
                dispatch_reason=f"{PLATFORM_FLAGS[data.platform]} is disabled.",
            )

    video_context = agents.video_discovery_context(topic)
    retries_used = 0
    script = None
    hook_score = 0
    generation_error = None
    for attempt in range(3):
        retries_used = attempt
        try:
            result = agents.content_script(
                topic,
                data.platform,
                hook_max_words=12,
                video_context=video_context,
            )
            script = result["script"]
            hook = script.get("hook")
            hook = hook if isinstance(hook, str) else ""
            script["hook"] = hook
            hook_score = _score_hook(hook)
            retries_used = attempt
            if hook_score >= 70:
                break
        except agents.AgentError as exc:
            generation_error = exc
            break
        except Exception as exc:
            log.exception("Pipeline run %s script generation crashed", run_id)
            generation_error = agents.AgentError(f"Unexpected error: {type(exc).__name__}", 500)
            break

    if script is None:
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            run.status = "failed"
            db.commit()
            body = _pipeline_response(
                run, dry_run=data.dry_run, retries_used=retries_used,
                deduplicated=False, webhook_dispatched=False,
                dispatch_status="skipped",
                dispatch_reason="Script generation failed; no Activepieces dispatch was attempted.",
            )
        return JSONResponse({"detail": str(generation_error), **body}, status_code=generation_error.status)

    title = script["title"][:300]
    with Session() as db:
        content = ContentItem(tenant_id=tenant_id, title=title, platform=data.platform, script_json=script)
        db.add(content)
        db.flush()
        content_item_id = content.id
        run = db.get(PipelineRun, run_id)
        run.hook_score = hook_score
        run.status = "pending" if hook_score >= 70 else "hook_failed"
        db.commit()

    webhook_url = (data.webhook_url or "").strip() or agents.env("ACTIVEPIECES_WEBHOOK_URL")
    webhook_dispatched = False
    dispatch_status = "skipped"
    dispatch_reason = None
    if hook_score < 70:
        dispatch_reason = f"Hook score {hook_score} is below the required threshold of 70."
        log.warning("Pipeline run %s not dispatched: %s", run_id, dispatch_reason)
    elif not data.media_url and data.auto_render and media_pipeline.is_configured():
        with Session() as db:
            run = db.get(PipelineRun, run_id)
            run.status = "rendering"
            db.commit()
        background_tasks.add_task(
            _render_pipeline_background,
            run_id=run_id,
            content_item_id=content_item_id,
            idempotency_key=idempotency_key,
            topic_hash=topic_hash,
            platform=data.platform,
            script=script,
            publish_at=data.publish_at,
            dry_run=data.dry_run,
            hook_score=hook_score,
            webhook_url=webhook_url,
        )
        dispatch_status = "rendering"
        dispatch_reason = "Media rendering was queued; poll /pipeline/runs/{run_id} for the result."
    elif not data.media_url:
        if data.auto_render:
            dry_result = media_pipeline.DryRunRenderer().render(script)
            dispatch_status = dry_result["status"]
            dispatch_reason = dry_result["reason"]
        else:
            dispatch_status = "ready_for_media"
            dispatch_reason = "The script and SEO package are ready; media_url is required before dispatch."
        log.info("Pipeline run %s ready for media; Activepieces dispatch skipped", run_id)
    elif not webhook_url:
        dispatch_reason = "ACTIVEPIECES_WEBHOOK_URL is not configured."
        log.info("Pipeline run %s not dispatched: %s", run_id, dispatch_reason)
    else:
        payload = _activepieces_payload(
            content_item_id=content_item_id,
            idempotency_key=idempotency_key,
            topic_hash=topic_hash,
            platform=data.platform,
            script=script,
            media_url=data.media_url,
            publish_at=data.publish_at,
            dry_run=data.dry_run,
            hook_score=hook_score,
        )
        try:
            webhook_dispatched = True
            result = agents.send_to_activepieces(payload, webhook_url)
            if not isinstance(result, dict):
                result = {}
            video_url = result.get("video_url")
            external_post_id = result.get("external_post_id")
            with Session() as db:
                run = db.get(PipelineRun, run_id)
                run.video_url = video_url if isinstance(video_url, str) else None
                run.external_post_id = external_post_id if isinstance(external_post_id, str) else None
                if run.status != "hook_failed":
                    reported_status = result.get("status")
                    if reported_status in PIPELINE_STATUSES:
                        run.status = reported_status
                    elif run.external_post_id:
                        run.status = "posted"
                    elif run.video_url:
                        run.status = "rendered"
                db.commit()
            dispatch_status = "sent"
            dispatch_reason = None
        except agents.AgentError as exc:
            dispatch_status = "failed"
            dispatch_reason = str(exc)
            log.error("Pipeline run %s webhook failed: %s", run_id, exc)
            with Session() as db:
                run = db.get(PipelineRun, run_id)
                run.status = "failed"
                db.commit()

    with Session() as db:
        run = db.get(PipelineRun, run_id)
        return _pipeline_response(
            run, dry_run=data.dry_run, retries_used=retries_used,
            deduplicated=False, webhook_dispatched=webhook_dispatched,
            dispatch_status=dispatch_status,
            dispatch_reason=dispatch_reason,
        )


@app.get("/pipeline/runs/{run_id}", dependencies=[Depends(require_token)])
def get_pipeline_run(run_id: int, tenant_id: str = Depends(require_token)):
    with Session() as db:
        run = db.scalar(select(PipelineRun).where(
            PipelineRun.id == run_id,
            PipelineRun.tenant_id == tenant_id,
        ))
        if not run:
            raise HTTPException(404, "Pipeline run not found")
        return {
            "run_id": run.id,
            "idempotency_key": run.idempotency_key,
            "topic_hash": run.topic_hash,
            "platform": run.platform,
            "status": run.status,
            "hook_score": run.hook_score,
            "media_url": run.video_url,
            "dispatch_status": (
                "failed" if run.status == "failed"
                else "skipped" if run.status == "hook_failed"
                else "sent" if run.status in {"dispatched", "posted"} or run.external_post_id
                else "rendered" if run.status == "rendered" and run.video_url
                else "ready_for_media" if run.status == "pending"
                else run.status
            ),
            "dispatch_reason": (
                "Rendering or webhook delivery failed; see backend logs."
                if run.status == "failed"
                else "Media rendering is in progress."
                if run.status == "rendering"
                else "No public media URL is available."
                if run.status == "pending"
                else None
            ),
        }


@api.get("/agents")
def list_agents():
    llm = agents.llm_provider()
    n8n = bool(agents.env("N8N_WEBHOOK_URL"))
    return {
        "agents": [
            {"name": name, "configured": n8n if name == "n8n-publish" else bool(llm)}
            for name in AGENTS
        ],
        "platform_flags": {
            flag: _enabled_platform(platform)
            for platform, flag in PLATFORM_FLAGS.items()
        },
        "webhook_configured": bool(agents.env("ACTIVEPIECES_WEBHOOK_URL")),
    }


@api.get("/production-status")
def production_status():
    missing = _production_missing()
    image_missing = _production_missing(post_type="image")
    return {
        "research_configured": bool(agents.llm_provider()),
        "storage_configured": storage_pipeline.is_configured(),
        "cloudinary_configured": storage_pipeline.is_cloudinary_configured(),
        "legacy_upload_configured": storage_pipeline.is_legacy_upload_configured(),
        "tts_configured": media_pipeline.tts_is_configured(),
        "tts_provider": media_pipeline.tts_provider(),
        "visuals_configured": media_pipeline.visuals_are_configured(),
        "image_visuals_configured": media_pipeline.image_visual_provider() is not None,
        "visual_provider": media_pipeline.visual_provider(),
        "pexels_configured": media_pipeline.pexels_is_configured(),
        "unsplash_configured": media_pipeline.unsplash_is_configured(),
        "coverr_configured": media_pipeline.coverr_is_configured(),
        "runway_configured": media_pipeline.runway_is_configured(),
        "runway_fallback_enabled": media_pipeline.runway_fallback_enabled(),
        "video_provider": agents.env("VIDEO_PROVIDER") or "auto",
        "video_gen_configured": media_pipeline.video_gen_is_configured(),
        "supported_languages": list(media_pipeline.EDGE_VOICES),
        "tts_default_language": media_pipeline.default_language(),
        "watermark_text": media_pipeline.EAGLEBYTES_WATERMARK_TEXT,
        "watermark_position": "top-right",
        "watermark_opacity": agents.env("WATERMARK_OPACITY") or "0.8",
        "ffmpeg_configured": _ffmpeg_available(),
        "webhook_configured": bool(agents.env("ACTIVEPIECES_WEBHOOK_URL")),
        "platform_flags": {
            flag: _enabled_platform(platform)
            for platform, flag in PLATFORM_FLAGS.items()
        },
        "production_configured": not missing,
        "image_production_configured": not image_missing,
        "missing": missing,
        "image_missing": image_missing,
    }


def execute(name: str, data: RunInput, item: ContentItem | None) -> dict:
    if name == "trend-research":
        return agents.trend_research(data.topic, data.platform)
    if name == "content-script":
        return agents.content_script(data.topic, data.platform)
    if name == "optimization":
        return agents.optimization(item.platform, item.script_json, data.topic)
    return agents.send_to_n8n({
        "content_item_id": item.id, "title": item.title,
        "platform": item.platform, "script": item.script_json,
    })


@api.post("/agents/{agent_name}/run")
def run_agent(agent_name: str, data: RunInput, tenant_id: str = Depends(require_token)):
    if agent_name not in AGENTS:
        raise HTTPException(404, f"Unknown agent. Choose one of: {', '.join(AGENTS)}")
    data.topic = normalize_text(data.topic.strip())

    item = None
    if agent_name in ("trend-research", "content-script"):
        if not data.topic:
            raise HTTPException(422, "topic is required")
    else:
        if data.content_item_id is None:
            raise HTTPException(422, "content_item_id is required")
        with Session() as db:
            item = db.scalar(select(ContentItem).where(
                ContentItem.id == data.content_item_id,
                ContentItem.tenant_id == tenant_id,
            ))
        if not item:
            raise HTTPException(404, "Content item not found")

    with Session() as db:
        run = AgentRun(tenant_id=tenant_id, agent_name=agent_name, status="running", input_payload=data.model_dump())
        db.add(run)
        db.commit()  # releases the connection while the slow call runs

        started = time.perf_counter()
        code, output, error = 200, None, None
        try:
            output = execute(agent_name, data, item)
        except agents.AgentError as exc:
            code, error = exc.status, str(exc)
            log.error("Agent %s run %s failed: %s", agent_name, run.id, error)
        except Exception as exc:
            code, error = 500, f"Unexpected error: {type(exc).__name__}"
            log.exception("Agent %s run %s crashed", agent_name, run.id)

        run.latency_ms = round((time.perf_counter() - started) * 1000)
        run.status = "error" if error else "success"
        run.error_message = error

        if output and "script" in output:
            new_item = ContentItem(
                tenant_id=tenant_id,
                title=output["script"]["title"][:300],
                platform=item.platform if item else data.platform,
                script_json=output["script"],
            )
            db.add(new_item)
            db.flush()
            output["content_item_id"] = new_item.id
        elif output and agent_name == "n8n-publish":
            db.get(ContentItem, item.id).status = "sent"

        run.output_result = output
        db.commit()
        body = run_dict(run)

    if error:
        return JSONResponse({"detail": error, "run": body}, status_code=code)
    return body


@api.get("/runs")
def list_runs(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), tenant_id: str = Depends(require_token)):
    with Session() as db:
        rows = db.scalars(
            select(AgentRun)
            .where(AgentRun.tenant_id == tenant_id)
            .order_by(AgentRun.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return [run_dict(r) for r in rows]


@api.get("/content")
def list_content(limit: int = Query(50, ge=1, le=200), tenant_id: str = Depends(require_token)):
    with Session() as db:
        rows = db.scalars(
            select(ContentItem)
            .where(ContentItem.tenant_id == tenant_id)
            .order_by(ContentItem.id.desc())
            .limit(limit)
        )
        return [item_dict(c) for c in rows]


@api.get("/dashboard/stats")
def stats(tenant_id: str = Depends(require_token)):
    with Session() as db:
        by_status = dict(db.execute(
            select(AgentRun.status, func.count())
            .where(AgentRun.tenant_id == tenant_id)
            .group_by(AgentRun.status)
        ).all())
        average = db.scalar(select(func.avg(AgentRun.latency_ms)).where(AgentRun.tenant_id == tenant_id))
        content = db.scalar(
            select(func.count()).select_from(ContentItem).where(ContentItem.tenant_id == tenant_id)
        )
        production_metrics = _production_metrics(db, tenant_id)
    success, errors = by_status.get("success", 0), by_status.get("error", 0)
    finished = success + errors
    return {
        "total_runs": sum(by_status.values()),
        "successful_runs": success,
        "failed_runs": errors,
        "success_rate": round(success / finished * 100, 1) if finished else None,
        "avg_latency_ms": round(float(average)) if average is not None else None,
        "content_items": content,
        **production_metrics,
    }


app.include_router(api)
