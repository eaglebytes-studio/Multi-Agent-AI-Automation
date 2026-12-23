import logging
import os
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text

import agents
from db import IS_SQLITE, AgentRun, Base, ContentItem, Session, engine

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
