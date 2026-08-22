from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.config import DATABASE_URL, settings
from shared.db.base import Base
from shared.load_env import database_url_from_parts
from shared.db.models import (  # noqa: F401
    AttributeEvidenceRow,
    AttributeRow,
    DocumentRow,
    ProjectRow,
    QuestionRow,
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Migrations always run over Supabase's session-mode pooler (5432), even when
# POSTGRES_PORT is set to the 6543 transaction pooler for the long-running
# services. PgBouncer's transaction mode doesn't reliably support the
# multi-statement/DDL patterns Alembic uses; this one connection (via
# NullPool below — opened once, closed immediately) was never what exhausted
# Supabase's 15-client session-mode cap in the first place, so there's no
# trade-off in pinning it here. Only applies when using the Supabase
# host/parts path — a plain DATABASE_URL (e.g. local Docker Postgres) has no
# such pooler distinction and is used as-is.
MIGRATION_DATABASE_URL = (
    database_url_from_parts(
        user=settings.postgres_user,
        password=(settings.postgres_password or "").strip().strip('"').strip("'"),
        host=settings.postgres_host,
        port="5432",
        name=settings.postgres_db,
        sslmode=settings.postgres_sslmode,
    )
    if settings.postgres_host
    else DATABASE_URL
)

# ConfigParser treats % as interpolation. Alembic 1.13 escapes this, but
# passing the URL into the engine avoids a second parse of the password.
config.set_main_option("sqlalchemy.url", MIGRATION_DATABASE_URL.replace("%", "%%"))


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(
        MIGRATION_DATABASE_URL,
        poolclass=pool.NullPool,
        connect_args={"connect_timeout": 15},
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
