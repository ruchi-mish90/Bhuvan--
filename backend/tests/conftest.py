"""
Shared pytest fixtures.

These integration fixtures require a real Postgres instance (the models
use native postgresql.UUID / ENUM columns, which SQLite can't represent).
CI provisions Postgres as a service container (see
.github/workflows/backend-ci.yml). For local runs, point DATABASE_URL at
a disposable local/dev Postgres, e.g.:

    docker run --rm -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:16-alpine

Pure-logic unit tests (test_disaster_service.py's scoring math,
test_pipeline.py) don't use these fixtures and run without a database.
"""
from datetime import date, timedelta
from typing import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401 registers all models on Base.metadata
from app.config.settings import settings
from app.core.database import Base, get_db
from app.main import app


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(bind=test_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def sample_district(db_session):
    from app.repositories.district_repository import DistrictRepository

    repo = DistrictRepository(db_session)
    return await repo.create(
        name="Test District",
        state="Test State",
        code="TS-TST",
        latitude=20.0,
        longitude=78.0,
        population=100000,
    )


@pytest_asyncio.fixture
async def sample_climate_data(db_session, sample_district):
    from app.repositories.climate_repository import ClimateRepository

    repo = ClimateRepository(db_session)
    rows = []
    for i in range(10):
        row = await repo.create(
            district_id=sample_district.id,
            record_date=date.today() - timedelta(days=9 - i),
            temperature_avg_c=25.0 + i * 0.5,
            precipitation_mm=5.0 * i,
            humidity_pct=60.0,
            wind_speed_ms=5.0,
            source="TEST",
        )
        rows.append(row)
    return rows
