from alembic import context
from sqlalchemy import pool

from app.db import make_engine
from app.models import Base

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    # Tests and tools may set sqlalchemy.url on the Config; otherwise DATABASE_URL.
    return config.get_main_option("sqlalchemy.url") or None


def run_migrations_offline() -> None:
    from app.db import normalize_url
    from app.config import get_database_url

    context.configure(
        url=normalize_url(_url() or get_database_url()),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = make_engine(_url())
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,  # needed for SQLite ALTER; harmless on PostgreSQL
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
