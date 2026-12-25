import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text, create_engine, inspect, text, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

load_dotenv()


def database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        # Render's disk is wiped on every restart, so never fall back to SQLite there.
        if os.getenv("RENDER"):
            raise RuntimeError("DATABASE_URL is required on Render")
        return "sqlite:///./app.db"
    # SQLAlchemy 2.1 maps a bare postgresql:// to psycopg 3; we ship psycopg2.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url


URL = database_url()
IS_SQLITE = URL.startswith("sqlite")
engine = create_engine(
    URL,
    pool_pre_ping=True,
    connect_args={"check_same_thread": False} if IS_SQLITE else {"connect_timeout": 15},
)
Session = sessionmaker(engine, expire_on_commit=False)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_name: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(16))  # running | success | error
    input_payload: Mapped[dict] = mapped_column(JSON)
    output_result: Mapped[dict | None] = mapped_column(JSON)
    latency_ms: Mapped[int | None]
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class ContentItem(Base):
    __tablename__ = "content_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    platform: Mapped[str] = mapped_column(String(40))
    script_json: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | sent
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    topic_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    platform: Mapped[str] = mapped_column(Text, nullable=False)
    hook_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    video_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default=text("'pending'"))
    external_post_id: Mapped[str | None] = mapped_column(Text)
    views_24h: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class ProductionJob(Base):
    __tablename__ = "production_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    niche: Mapped[str] = mapped_column(Text, nullable=False)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en-US", server_default=text("'en-US'"))
    dry_run: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued", server_default=text("'queued'"))
    current_stage: Mapped[str | None] = mapped_column(String(32))
    stage_updated_at: Mapped[datetime | None] = mapped_column(DateTime)
    selected_topic: Mapped[str | None] = mapped_column(Text)
    angle_summary: Mapped[str | None] = mapped_column(Text)
    script_json: Mapped[dict | None] = mapped_column(JSON)
    media_url: Mapped[str | None] = mapped_column(Text)
    pipeline_run_id: Mapped[int | None] = mapped_column(Integer)
    views: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    likes: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    shares: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    comments: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    estimated_earnings_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default=text("0"))
    publish_at: Mapped[datetime | None] = mapped_column(DateTime)
    result_json: Mapped[dict | None] = mapped_column(JSON)
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


def ensure_production_job_stage_columns(bind: Engine | None = None) -> None:
    """Migrate additive stage, language, and real-metrics fields for existing databases."""
    target = bind or engine
    inspector = inspect(target)
    if not inspector.has_table("production_jobs"):
        return
    existing = {column["name"] for column in inspector.get_columns("production_jobs")}
    additions = {
        "current_stage": (String(32), None),
        "stage_updated_at": (DateTime(), None),
        "language": (String(10), "DEFAULT 'en-US' NOT NULL"),
        "views": (Integer(), "DEFAULT 0 NOT NULL"),
        "likes": (Integer(), "DEFAULT 0 NOT NULL"),
        "shares": (Integer(), "DEFAULT 0 NOT NULL"),
        "comments": (Integer(), "DEFAULT 0 NOT NULL"),
        "estimated_earnings_usd": (Float(), "DEFAULT 0 NOT NULL"),
    }
    with target.begin() as connection:
        for name, (column_type, constraints) in additions.items():
            if name in existing:
                continue
            type_sql = column_type.compile(dialect=connection.dialect)
            suffix = f" {constraints}" if constraints else ""
            connection.execute(text(f"ALTER TABLE production_jobs ADD COLUMN {name} {type_sql}{suffix}"))
        connection.execute(text(
            "UPDATE production_jobs "
            "SET current_stage = CASE "
            "WHEN status = 'researching' THEN 'researching' "
            "WHEN status = 'scripting' THEN 'scripting' "
            "WHEN status = 'rendering' THEN 'tts' "
            "WHEN status = 'completed' THEN 'completed' "
            "WHEN status IN ('failed', 'hook_failed') THEN 'failed' "
            "ELSE 'researching' END "
            "WHERE current_stage IS NULL"
        ))
        connection.execute(text(
            "UPDATE production_jobs SET stage_updated_at = updated_at WHERE stage_updated_at IS NULL"
        ))
        connection.execute(text(
            "UPDATE production_jobs SET language = 'en-US' WHERE language IS NULL"
        ))
        for column in ("views", "likes", "shares", "comments", "estimated_earnings_usd"):
            connection.execute(text(
                f"UPDATE production_jobs SET {column} = 0 WHERE {column} IS NULL"
            ))


def recover_stale_production_jobs(
    *,
    stale_after_seconds: int = 600,
    now: datetime | None = None,
    include_recent: bool = False,
) -> int:
    if stale_after_seconds < 1:
        raise ValueError("stale_after_seconds must be positive")
    current_time = now or utcnow()
    if current_time.tzinfo is not None:
        current_time = current_time.astimezone(timezone.utc).replace(tzinfo=None)
    cutoff = current_time - timedelta(seconds=stale_after_seconds)
    conditions = [
        ProductionJob.status.in_(("researching", "scripting", "rendering", "simulating_media")),
    ]
    if not include_recent:
        conditions.append(ProductionJob.updated_at < cutoff)
    statement = (
        update(ProductionJob)
        .where(*conditions)
        .values(
            status="failed",
            current_stage="failed",
            stage_updated_at=current_time,
            error_message="Job interrupted by server restart or render timeout",
            updated_at=current_time,
        )
    )
    with Session.begin() as session:
        result = session.execute(statement)
    return int(result.rowcount or 0)
