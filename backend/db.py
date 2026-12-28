import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, MetaData, String, Text, UniqueConstraint, create_engine, inspect, text, update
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
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False, default="default", server_default=text("'default'"), index=True)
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
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False, default="default", server_default=text("'default'"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    platform: Mapped[str] = mapped_column(String(40))
    script_json: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | sent
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_pipeline_runs_tenant_idempotency"),
        UniqueConstraint("tenant_id", "topic_hash", name="uq_pipeline_runs_tenant_topic"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False, default="default", server_default=text("'default'"), index=True)
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False)
    topic_hash: Mapped[str] = mapped_column(Text, nullable=False)
    platform: Mapped[str] = mapped_column(Text, nullable=False)
    hook_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    video_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default=text("'pending'"))
    external_post_id: Mapped[str | None] = mapped_column(Text)
    views_24h: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("CURRENT_TIMESTAMP"))


class ProductionJob(Base):
    __tablename__ = "production_jobs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_production_jobs_tenant_idempotency"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False, default="default", server_default=text("'default'"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    target_account_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list, server_default=text("'[]'"))
    niche: Mapped[str] = mapped_column(Text, nullable=False)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)
    post_type: Mapped[str] = mapped_column(String(10), nullable=False, default="video", server_default=text("'video'"))
    genre: Mapped[str] = mapped_column(String(32), nullable=False, default="auto", server_default=text("'auto'"))
    visual_style: Mapped[str] = mapped_column(String(32), nullable=False, default="real_cinematic", server_default=text("'real_cinematic'"))
    animation_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="auto", server_default=text("'auto'"))
    style_anchor: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    format_length: Mapped[str] = mapped_column(String(16), nullable=False, default="short", server_default=text("'short'"))
    narrative_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="single", server_default=text("'single'"))
    series_id: Mapped[str | None] = mapped_column(String(128))
    episode_number: Mapped[int | None] = mapped_column(Integer)
    world_consistency: Mapped[str | None] = mapped_column(Text)
    caption: Mapped[str | None] = mapped_column(Text)
    hashtags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list, server_default=text("'[]'"))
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


class ScheduledPost(Base):
    __tablename__ = "scheduled_posts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_scheduled_posts_tenant_idempotency"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    schedule_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="scheduled", server_default=text("'scheduled'"))
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_job_id: Mapped[int | None] = mapped_column(Integer)
    last_job_status: Mapped[str | None] = mapped_column(String(32))
    last_error: Mapped[str | None] = mapped_column(Text)
    active_idempotency_key: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class ConnectedAccount(Base):
    __tablename__ = "connected_accounts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "platform", "external_account_id", name="uq_connected_accounts_identity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    external_account_id: Mapped[str] = mapped_column(String(255), nullable=False)
    handle: Mapped[str] = mapped_column(String(255), nullable=False)
    access_token_ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token_ciphertext: Mapped[str | None] = mapped_column(Text)
    scope: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class OAuthState(Base):
    __tablename__ = "oauth_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


def ensure_tenant_schema(bind: Engine | None = None) -> None:
    """Add tenant ownership to legacy tables and replace global dedupe constraints."""
    target = bind or engine
    inspector = inspect(target)
    additions = {
        "agent_runs": {"tenant_id": "VARCHAR(128) DEFAULT 'default' NOT NULL"},
        "content_items": {"tenant_id": "VARCHAR(128) DEFAULT 'default' NOT NULL"},
        "pipeline_runs": {"tenant_id": "VARCHAR(128) DEFAULT 'default' NOT NULL"},
        "production_jobs": {
            "tenant_id": "VARCHAR(128) DEFAULT 'default' NOT NULL",
            "target_account_ids": "JSON DEFAULT '[]' NOT NULL",
        },
    }
    for table_name, columns in additions.items():
        if not inspector.has_table(table_name):
            continue
        existing = {column["name"] for column in inspector.get_columns(table_name)}
        with target.begin() as connection:
            for name, definition in columns.items():
                if name not in existing:
                    connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {name} {definition}"))

    for model in (ProductionJob, PipelineRun):
        table = model.__table__
        unique_columns = {
            tuple(constraint["column_names"])
            for constraint in inspect(target).get_unique_constraints(table.name)
        }
        old_global_unique = any(
            len(columns) == 1 and columns[0] in {"idempotency_key", "topic_hash"}
            for columns in unique_columns
        )
        if old_global_unique and target.dialect.name == "sqlite":
            metadata = MetaData()
            replacement = table.to_metadata(metadata, name=f"_tenant_upgrade_{table.name}")
            replacement.indexes.clear()
            with target.begin() as connection:
                replacement.create(connection)
                old_columns = {column["name"] for column in inspect(connection).get_columns(table.name)}
                shared = [column.name for column in table.columns if column.name in old_columns]
                names = ", ".join(f'"{name}"' for name in shared)
                connection.execute(text(
                    f'INSERT INTO "{replacement.name}" ({names}) SELECT {names} FROM "{table.name}"'
                ))
                connection.execute(text(f'DROP TABLE "{table.name}"'))
                connection.execute(text(
                    f'ALTER TABLE "{replacement.name}" RENAME TO "{table.name}"'
                ))
                for index in table.indexes:
                    index.create(connection, checkfirst=True)
        elif old_global_unique and target.dialect.name == "postgresql":
            preparer = target.dialect.identifier_preparer
            with target.begin() as connection:
                for constraint in inspect(target).get_unique_constraints(table.name):
                    columns = tuple(constraint["column_names"])
                    if len(columns) != 1 or columns[0] not in {"idempotency_key", "topic_hash"}:
                        continue
                    constraint_name = constraint.get("name")
                    if constraint_name:
                        connection.execute(text(
                            f"ALTER TABLE {preparer.quote(table.name)} DROP CONSTRAINT "
                            f"{preparer.quote(constraint_name)}"
                        ))
                for constraint in table.constraints:
                    if isinstance(constraint, UniqueConstraint):
                        column_names = tuple(column.name for column in constraint.columns)
                        if len(column_names) > 1:
                            connection.execute(text(
                                f"ALTER TABLE {preparer.quote(table.name)} ADD CONSTRAINT "
                                f"{preparer.quote(constraint.name)} UNIQUE "
                                f"({', '.join(preparer.quote(name) for name in column_names)})"
                            ))
    for model in (AgentRun, ContentItem, PipelineRun, ProductionJob, ScheduledPost, ConnectedAccount, OAuthState):
        for index in model.__table__.indexes:
            index.create(target, checkfirst=True)


def ensure_production_job_stage_columns(bind: Engine | None = None) -> None:
    """Migrate additive production settings, stage, language, and metrics fields."""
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
        "post_type": (String(10), "DEFAULT 'video' NOT NULL"),
        "genre": (String(32), "DEFAULT 'auto' NOT NULL"),
        "visual_style": (String(32), "DEFAULT 'real_cinematic' NOT NULL"),
        "animation_mode": (String(16), "DEFAULT 'auto' NOT NULL"),
        "style_anchor": (Text(), "DEFAULT '' NOT NULL"),
        "format_length": (String(16), "DEFAULT 'short' NOT NULL"),
        "narrative_mode": (String(16), "DEFAULT 'single' NOT NULL"),
        "series_id": (String(128), None),
        "episode_number": (Integer(), None),
        "world_consistency": (Text(), None),
        "caption": (Text(), None),
        "hashtags": (JSON(), "DEFAULT '[]' NOT NULL"),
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
