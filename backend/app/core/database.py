"""
Database engine + session management (async, for Supabase Postgres).
"""
from typing import AsyncGenerator
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config.settings import settings


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


def _prepare_asyncpg_url(raw_url: str) -> tuple[str, dict]:
    """
    asyncpg does not understand the libpq-style `sslmode` query param that
    psycopg2 / most copy-pasted Postgres connection strings use. If it's
    present (e.g. from a Supabase connection string), strip it out of the
    URL and translate it into the `connect_args` asyncpg actually expects,
    so the app doesn't crash with:
        TypeError: connect() got an unexpected keyword argument 'sslmode'
    """
    parts = urlsplit(raw_url)
    query_pairs = parse_qsl(parts.query, keep_blank_values=True)

    sslmode = None
    remaining_pairs = []
    for key, value in query_pairs:
        if key.lower() == "sslmode":
            sslmode = value.lower()
        else:
            remaining_pairs.append((key, value))

    clean_url = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(remaining_pairs), parts.fragment)
    )

    connect_args: dict = {}
    if "asyncpg" in parts.scheme and sslmode in ("require", "verify-ca", "verify-full"):
        # asyncpg's equivalent of "require SSL" is passing ssl=True
        # (it uses Python's ssl module directly rather than sslmode strings).
        connect_args["ssl"] = True

    # Fail fast instead of hanging for tens of seconds on a dead/stalled
    # connection (e.g. a dropped network path or an idle-connection reap on
    # Supabase's side). Without this, a stalled connection just hangs until
    # the OS-level TCP timeout kicks in, which is what produced the 25s+
    # "connection was closed in the middle of operation" errors.
    connect_args["command_timeout"] = 15  # seconds, client-side per-query timeout
    connect_args["server_settings"] = {"statement_timeout": "15000"}  # ms, server-side

    # Supabase's pooled connection strings (both the "Transaction pooler" on
    # port 6543 and, depending on project settings, the session pooler too)
    # run through PgBouncer in a mode that does not support server-side
    # prepared statements. asyncpg uses prepared statements for every query
    # by default, which otherwise fails on *every single query* with errors
    # like `prepared statement "__asyncpg_stmt_1__" does not exist` -- surfacing
    # in the API simply as a blanket 500 on every DB-backed endpoint. Setting
    # statement_cache_size to 0 makes asyncpg send plain queries instead, which
    # works against both a direct connection and any PgBouncer pooling mode.
    connect_args["statement_cache_size"] = 0

    return clean_url, connect_args


_clean_database_url, _connect_args = _prepare_asyncpg_url(settings.DATABASE_URL)

engine = create_async_engine(
    _clean_database_url,
    echo=settings.DEBUG and settings.APP_ENV == "development",
    pool_pre_ping=True,
    # Kept conservative on purpose: Supabase's Session pooler (port 5432)
    # hard-caps concurrent clients at 15 total, and even the Transaction
    # pooler (port 6543, recommended for a web backend -- see .env.example)
    # has a shared project-wide ceiling. A single page load here fires ~9
    # concurrent API calls, each wanting its own connection, so keeping
    # pool_size + max_overflow comfortably under the pooler's cap avoids
    # `(EMAXCONNSESSION) max clients reached` errors under normal use.
    pool_size=5,
    max_overflow=5,
    # Proactively recycle connections older than 5 minutes. Managed Postgres
    # providers (Supabase included) and the network paths in between often
    # silently drop idle/long-lived connections after some threshold;
    # pool_pre_ping only catches a dead connection *before* it's checked out,
    # not one that dies mid-query, so recycling on a timer reduces how often
    # a stale connection gets handed out in the first place.
    pool_recycle=300,
    connect_args=_connect_args,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields a DB session per request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """Create tables on startup in dev if they don't exist (Alembic drives prod)."""
    if settings.APP_ENV == "development":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
