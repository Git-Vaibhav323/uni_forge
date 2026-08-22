from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

_engine = None
_SessionLocal = None


def use_engine(engine: Engine) -> None:
    """Bind the session factory to an engine that already exists.

    Background jobs open their own session — the request that queued them has
    already returned and closed its own — so they resolve the factory at
    runtime rather than receiving a session. That makes this seam necessary:
    without it a test cannot point the worker at the same database it asserts
    against, and background work would be untestable.
    """
    global _engine, _SessionLocal
    _engine = engine
    _SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def configure_engine(database_url: str) -> None:
    global _engine, _SessionLocal
    kwargs: dict = {"pool_pre_ping": True}
    if database_url.endswith(":memory:"):
        # Every new connection to `:memory:` gets its own empty database, so a
        # pooled engine silently hands out blank schemas. One shared connection
        # is the only configuration where in-memory SQLite behaves like a
        # database at all.
        kwargs.update(
            {
                "connect_args": {"check_same_thread": False},
                "poolclass": StaticPool,
            }
        )
    elif database_url.startswith("postgresql"):
        kwargs.update(
            {
                "pool_size": 5,
                "max_overflow": 5,
                "pool_recycle": 280,
                "pool_timeout": 10,
                "connect_args": {
                    "connect_timeout": 8,
                    "keepalives": 1,
                    "keepalives_idle": 30,
                    "keepalives_interval": 10,
                    "keepalives_count": 3,
                    # Required for Supabase's transaction-mode pooler
                    # (PgBouncer): a named server-side prepared statement
                    # from one client can get reused against a different
                    # client's transaction on the next pooled connection,
                    # since PgBouncer hands out the underlying Postgres
                    # connection to whichever client is next in line — not
                    # optional to disable, it silently misbehaves otherwise.
                    "prepare_threshold": None,
                },
            }
        )
    _engine = create_engine(database_url, **kwargs)
    _SessionLocal = sessionmaker(bind=_engine, autocommit=False, autoflush=False)


def get_session_factory() -> sessionmaker[Session]:
    if _SessionLocal is None:
        raise RuntimeError("Database not configured — call configure_engine first")
    return _SessionLocal


def get_db(database_url: str) -> Generator[Session, None, None]:
    configure_engine(database_url)
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
