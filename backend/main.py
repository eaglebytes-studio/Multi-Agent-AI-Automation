import asyncio
import hashlib
import logging
import os
import re
import secrets
import shutil
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Callable, Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, text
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
    ContentItem,
    PipelineRun,
    ProductionJob,
    Session,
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
    stale_after_seconds = _production_job_stale_seconds()
    recovered = recover_stale_production_jobs(
        stale_after_seconds=stale_after_seconds,
        include_recent=True,
    )
    if recovered:
        log.warning("production_reaper recovered=%s reason=stale_on_startup", recovered)
    reaper = asyncio.create_task(_production_job_reaper(stale_after_seconds))
    try:
        yield
    finally:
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
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)


def require_token(authorization: str = Header(default="")):
    token = os.getenv("API_ACCESS_TOKEN", "").strip()
    if not token:
        if IS_SQLITE:  # local development
            return
        raise HTTPException(503, "Set API_ACCESS_TOKEN on the backend")
    if not secrets.compare_digest(authorization.encode("utf-8"), f"Bearer {token}".encode("utf-8")):
        raise HTTPException(401, "Missing or wrong access token")


api = APIRouter(prefix="/api", dependencies=[Depends(require_token)])


class RunInput(BaseModel):
    topic: str = Field(default="", max_length=1000)  # topic, or the goal for optimization
    platform: str = Field(default="Instagram Reels", min_length=1, max_length=40)
    content_item_id: int | None = Field(default=None, ge=1, le=2_147_483_647)


class PipelineInput(BaseModel):
    topic: str = Field(min_length=1, max_length=1000)
    platform: Literal["Instagram Reels", "YouTube Shorts", "Facebook"]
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


class AutoProduceInput(BaseModel):
    niche: str = Field(min_length=1, max_length=1000)
    platform: Literal["Instagram Reels", "YouTube Shorts", "Facebook"]
    language: Literal["en-US", "hi-IN", "bn-IN", "es-ES", "fr-FR", "pt-BR"] | None = None
    dry_run: bool = True
    idempotency_key: str | None = Field(default=None, max_length=255)
    publish_at: datetime | None = None

    @field_validator("niche", "idempotency_key", mode="before")
    @classmethod
    def strip_auto_produce_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class ProductionMetricsPatch(BaseModel):
    views: int | None = Field(default=None, ge=0)
    likes: int | None = Field(default=None, ge=0)
    shares: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    estimated_earnings_usd: float | None = Field(default=None, ge=0, allow_inf_nan=False)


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
}
PIPELINE_STATUSES = {"pending", "rendering", "hook_failed", "rendered", "dispatched", "posted", "failed"}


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


def _find_pipeline_duplicate(db, idempotency_key: str, topic_hash: str) -> PipelineRun | None:
    return db.scalar(select(PipelineRun).where(PipelineRun.idempotency_key == idempotency_key)) or db.scalar(
        select(PipelineRun).where(PipelineRun.topic_hash == topic_hash)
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
            "skipped": "idle",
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
            public_trace.append({
                "agent_id": agent_id,
                "role": item.get("role") if isinstance(item.get("role"), str) else agent_id,
                "status": trace_statuses.get(item.get("status"), "idle"),
                "latency_ms": max(0, latency) if isinstance(latency, int) else 0,
                **({"detail": item["detail"]} if isinstance(item.get("detail"), str) else {}),
            })
        result["agent_trace"] = public_trace
    return {
        "job_id": job.id,
        "idempotency_key": job.idempotency_key,
        "niche": job.niche,
        "platform": job.platform,
        "language": job.language,
        "dry_run": job.dry_run,
        "status": job.status,
        "current_stage": current_stage,
        "stage_updated_at": _iso_utc(job.stage_updated_at or job.updated_at),
        "selected_topic": job.selected_topic,
        "angle_summary": job.angle_summary,
        "script": job.script_json,
        "media_url": job.media_url,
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


def _production_metrics(db) -> dict:
    job_count = db.scalar(select(func.count()).select_from(ProductionJob)) or 0
    published_count = db.scalar(
        select(func.count(ProductionJob.id))
        .join(PipelineRun, ProductionJob.pipeline_run_id == PipelineRun.id)
        .where(
            (PipelineRun.status == "posted")
            | (
                PipelineRun.external_post_id.is_not(None)
                & (PipelineRun.external_post_id != "")
            )
        )
    ) or 0
    totals = {
        column: int(db.scalar(select(func.coalesce(func.sum(getattr(ProductionJob, column)), 0))) or 0)
        for column in ("views", "likes", "shares", "comments")
    }
    earnings = db.scalar(
        select(func.coalesce(func.sum(ProductionJob.estimated_earnings_usd), 0.0))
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


def _production_missing(*, platform: str | None = None) -> list[dict]:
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
    if not media_pipeline.tts_is_configured():
        missing.append(_missing_group(
            "tts",
            (
                ("MEDIA_TTS_URL", "MEDIA_TTS_API_KEY"),
                ("TTS_PROVIDER",),
            ),
            required_values={("TTS_PROVIDER",): {"TTS_PROVIDER": "edge"}},
        ))
    if not media_pipeline.visuals_are_configured() and not media_pipeline.video_gen_is_configured():
        missing.append(_missing_group(
            "visuals_or_video",
            (
                ("MEDIA_VISUAL_URL", "MEDIA_VISUAL_API_KEY"),
                ("PEXELS_API_KEY",),
                ("UNSPLASH_ACCESS_KEY",),
                ("VIDEO_GEN_URL", "VIDEO_GEN_API_KEY"),
            ),
        ))
    if not _ffmpeg_available():
        missing.append(_missing_group("ffmpeg", (("FFMPEG_BIN",),)))
    if not agents.env("ACTIVEPIECES_WEBHOOK_URL"):
        missing.append(_missing_group("webhook", (("ACTIVEPIECES_WEBHOOK_URL",),)))
    if platform and not _enabled_platform(platform):
        missing.append(_missing_group("platform", ((PLATFORM_FLAGS[platform],),)))
    return missing


def _handoff_produced_video(
    *,
    job_id: int,
    idempotency_key: str,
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
    with Session() as db:
        existing = _find_pipeline_duplicate(db, idempotency_key, topic_hash)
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
                title=production["script"]["title"][:300],
                platform=platform,
                script_json=production["script"],
            )
            run = PipelineRun(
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
                existing = _find_pipeline_duplicate(db, idempotency_key, topic_hash)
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
        language = job.language
        dry_run = job.dry_run
        idempotency_key = job.idempotency_key
        publish_at = job.publish_at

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
        media_stages = {"tts", "visuals", "caption_sync", "ffmpeg", "upload"}
        mark_progress(event, status="rendering" if stage_name in media_stages else None)

    try:
        production = production_pipeline.run_production(
            niche,
            platform,
            dry_run=dry_run,
            language=language,
            on_stage=mark_pipeline_stage,
            hook_scorer=_score_hook,
            on_step=mark_production_progress,
            on_agent=update_agent_trace,
        )
        result = {
            "selected_topic": production["selected_topic"],
            "angle_summary": production["angle_summary"],
            "research": production["research"],
            "hook_score": production["hook_score"],
            "retries_used": production["retries_used"],
            "media": production["media"],
            "media_url": production["media_url"],
        }
        handoff = (
            {
                "dispatch_status": "skipped",
                "dispatch_reason": "Dry-run is enabled; no pipeline run or Activepieces request was created.",
            }
            if dry_run
            else _handoff_produced_video(
                job_id=job_id,
                idempotency_key=idempotency_key,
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
        log.warning("production_job job_id=%s stage=scripting event=hook_failed", job_id)
        finish_unstarted_agents("Not reached because hook quality validation failed")
        _update_production_job(
            job_id,
            status="hook_failed",
            current_stage="failed",
            error_message=f"scripting failed: {str(exc)}",
            result_json={
                "hook_score": exc.hook_score,
                "retries_used": exc.retries_used,
                "agent_trace": [dict(item) for item in agent_trace],
            },
        )
    except Exception as exc:
        stage = getattr(exc, "stage", None) or current_stage["name"]
        if (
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
                    f"{stage} stage failed",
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
            result_json={"agent_trace": [dict(item) for item in agent_trace]},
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
) -> dict:
    title = script["title"][:300]
    return {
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
    }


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


@app.post("/pipeline/auto-produce", dependencies=[Depends(require_token)])
def auto_produce(data: AutoProduceInput, background_tasks: BackgroundTasks):
    niche = " ".join(normalize_text(data.niche).split())
    if not niche:
        raise HTTPException(422, "niche is required")
    idempotency_key = data.idempotency_key
    if idempotency_key is not None and not idempotency_key:
        raise HTTPException(422, "idempotency_key must not be empty")
    idempotency_key = idempotency_key or f"auto-{uuid4().hex}"
    language = data.language or media_pipeline.default_language()

    if not data.dry_run:
        missing = _production_missing(platform=data.platform)
        if missing:
            return JSONResponse(
                {
                    "detail": "Auto-production is not ready; configure one option for each missing component.",
                    "missing": missing,
                },
                status_code=503,
            )

    with Session() as db:
        existing = db.scalar(
            select(ProductionJob).where(ProductionJob.idempotency_key == idempotency_key)
        )
        if existing:
            return {"job": _production_job_dict(existing, deduplicated=True)}
        job = ProductionJob(
            idempotency_key=idempotency_key,
            niche=niche,
            platform=data.platform,
            language=language,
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
            existing = db.scalar(
                select(ProductionJob).where(ProductionJob.idempotency_key == idempotency_key)
            )
            if existing:
                return {"job": _production_job_dict(existing, deduplicated=True)}
            raise
        db.refresh(job)
        job_id = job.id

    background_tasks.add_task(_run_production_job, job_id)
    with Session() as db:
        job = db.get(ProductionJob, job_id)
        return {"job": _production_job_dict(job)}


@app.get("/pipeline/auto-produce", dependencies=[Depends(require_token)])
def list_auto_production_jobs(limit: int = Query(default=25, ge=1, le=100)):
    with Session() as db:
        jobs = db.scalars(
            select(ProductionJob)
            .order_by(ProductionJob.created_at.desc(), ProductionJob.id.desc())
            .limit(limit)
        ).all()
        return {
            "jobs": [_production_job_dict(job) for job in jobs],
            "totals": _production_metrics(db),
        }


@app.get("/pipeline/auto-produce/{job_id}", dependencies=[Depends(require_token)])
def get_auto_production_job(job_id: int):
    with Session() as db:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(404, "Auto-production job not found")
        return {"job": _production_job_dict(job)}


@app.patch("/pipeline/auto-produce/{job_id}/metrics", dependencies=[Depends(require_token)])
def patch_auto_production_metrics(job_id: int, data: ProductionMetricsPatch):
    values = {
        key: value
        for key, value in data.model_dump(exclude_unset=True).items()
        if value is not None
    }
    if not values:
        raise HTTPException(422, "Provide at least one non-negative production metric")

    with Session() as db:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(404, "Auto-production job not found")
        for key, value in values.items():
            setattr(job, key, value)
        job.updated_at = utcnow()
        db.commit()
        db.refresh(job)
        return {"job": _production_job_dict(job)}


@app.post("/pipeline/run", dependencies=[Depends(require_token)])
def run_pipeline(data: PipelineInput, background_tasks: BackgroundTasks):
    topic = " ".join(normalize_text(data.topic).split())
    if not topic:
        raise HTTPException(422, "topic is required")
    idempotency_key = data.idempotency_key.strip()
    if not idempotency_key:
        raise HTTPException(422, "idempotency_key is required")
    topic_hash = _topic_hash(topic)

    with Session() as db:
        existing = _find_pipeline_duplicate(db, idempotency_key, topic_hash)
        if existing:
            return _pipeline_response(
                existing, dry_run=data.dry_run, retries_used=0,
                deduplicated=True, webhook_dispatched=False,
                dispatch_status="deduplicated",
                dispatch_reason="An existing run matched the idempotency key or normalized topic.",
            )

        run = PipelineRun(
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
            existing = _find_pipeline_duplicate(db, idempotency_key, topic_hash)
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
        content = ContentItem(title=title, platform=data.platform, script_json=script)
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
def get_pipeline_run(run_id: int):
    with Session() as db:
        run = db.get(PipelineRun, run_id)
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
    return {
        "research_configured": bool(agents.llm_provider()),
        "storage_configured": storage_pipeline.is_configured(),
        "cloudinary_configured": storage_pipeline.is_cloudinary_configured(),
        "legacy_upload_configured": storage_pipeline.is_legacy_upload_configured(),
        "tts_configured": media_pipeline.tts_is_configured(),
        "tts_provider": media_pipeline.tts_provider(),
        "visuals_configured": media_pipeline.visuals_are_configured(),
        "visual_provider": media_pipeline.visual_provider(),
        "pexels_configured": media_pipeline.pexels_is_configured(),
        "unsplash_configured": media_pipeline.unsplash_is_configured(),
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
        "missing": missing,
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
def run_agent(agent_name: str, data: RunInput):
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
            item = db.get(ContentItem, data.content_item_id)
        if not item:
            raise HTTPException(404, "Content item not found")

    with Session() as db:
        run = AgentRun(agent_name=agent_name, status="running", input_payload=data.model_dump())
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
def list_runs(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    with Session() as db:
        rows = db.scalars(select(AgentRun).order_by(AgentRun.id.desc()).limit(limit).offset(offset))
        return [run_dict(r) for r in rows]


@api.get("/content")
def list_content(limit: int = Query(50, ge=1, le=200)):
    with Session() as db:
        rows = db.scalars(select(ContentItem).order_by(ContentItem.id.desc()).limit(limit))
        return [item_dict(c) for c in rows]


@api.get("/dashboard/stats")
def stats():
    with Session() as db:
        by_status = dict(db.execute(select(AgentRun.status, func.count()).group_by(AgentRun.status)).all())
        average = db.scalar(select(func.avg(AgentRun.latency_ms)))
        content = db.scalar(select(func.count()).select_from(ContentItem))
        production_metrics = _production_metrics(db)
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
