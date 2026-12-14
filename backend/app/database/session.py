"""SQLAlchemy engine and session lifecycle management."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


def build_engine(database_url: str, echo: bool = False) -> Engine:
    """Create a SQLAlchemy engine configured for PostgreSQL or SQLite."""
    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


def get_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to the active settings DATABASE_URL."""
    cfg = settings or get_settings()
    engine = build_engine(cfg.DATABASE_URL, echo=cfg.DB_ECHO)
    return sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


_default_session_factory = get_session_factory()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session per request."""
    db = _default_session_factory()
    try:
        yield db
    finally:
        db.close()


def check_db_connection(db: Session) -> bool:
    """Execute a lightweight SELECT 1 probe to verify DB connectivity."""
    db.execute(text("SELECT 1"))
    return True

