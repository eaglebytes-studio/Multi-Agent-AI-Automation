import hashlib
import logging
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

import agents
from db import IS_SQLITE, AgentRun, Base, ContentItem, PipelineRun, Session, engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("app")

AGENTS = ("trend-research", "content-script", "optimization", "n8n-publish")
DEFAULT_ORIGINS = "https://frontend-livc.vercel.app,http://localhost:5173"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Multi-Agent AI Automation", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip().rstrip("/") for o in (os.getenv("CORS_ORIGINS") or DEFAULT_ORIGINS).split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


def require_token(authorization: str = Header(default="")):
    token = os.getenv("API_ACCESS_TOKEN", "")
    if not token:
        if IS_SQLITE:  # local development
            return
        raise HTTPException(503, "Set API_ACCESS_TOKEN on the backend")
    if not secrets.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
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
PIPELINE_STATUSES = {"pending", "hook_failed", "rendered", "posted", "failed"}


def _topic_hash(topic: str) -> str:
    normalized = " ".join(topic.split()).casefold()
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
    }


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


@app.post("/pipeline/run", dependencies=[Depends(require_token)])
def run_pipeline(data: PipelineInput):
    topic = " ".join(data.topic.split())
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
            )

    retries_used = 0
    script = None
    hook_score = 0
    generation_error = None
    for attempt in range(3):
        retries_used = attempt
        try:
            result = agents.content_script(topic, data.platform, hook_max_words=12)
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
    if webhook_url:
        payload = {
            "content_item_id": content_item_id,
            "idempotency_key": idempotency_key,
            "topic_hash": topic_hash,
            "title": title,
            "platform": data.platform,
            "status": "pending" if hook_score >= 70 else "hook_failed",
            "hook_score": hook_score,
            "dry_run": data.dry_run,
            "video_url": None,
            "external_post_id": None,
            "script": script,
        }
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
        except agents.AgentError as exc:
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
        )


@api.get("/agents")
def list_agents():
    llm = agents.llm_provider()
    n8n = bool(agents.env("N8N_WEBHOOK_URL"))
    return [{"name": name, "configured": n8n if name == "n8n-publish" else bool(llm)} for name in AGENTS]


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
    data.topic = data.topic.strip()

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
    success, errors = by_status.get("success", 0), by_status.get("error", 0)
    finished = success + errors
    return {
        "total_runs": sum(by_status.values()),
        "successful_runs": success,
        "failed_runs": errors,
        "success_rate": round(success / finished * 100, 1) if finished else None,
        "avg_latency_ms": round(float(average)) if average is not None else None,
        "content_items": content,
    }


app.include_router(api)
