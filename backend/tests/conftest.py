import asyncio
import os

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

_base_url = make_url(
    os.environ.get(
        "DATABASE_URL", "postgresql+asyncpg://clarident:clarident@localhost:5432/clarident"
    )
)
TEST_DATABASE = f"{_base_url.database}_test"

# Settings are read once, so the test database has to be selected before the app is imported.
os.environ["DATABASE_URL"] = _base_url.set(database=TEST_DATABASE).render_as_string(
    hide_password=False
)
os.environ["DB_NULL_POOL"] = "true"
os.environ["MOCK_AI"] = "true"

from app.core.database import Base, get_engine, get_sessionmaker  # noqa: E402
from app.main import app  # noqa: E402
from app.scripts.seed import DEMO_PASSWORD, DEMO_PATIENT_EMAIL, seed  # noqa: E402

from .images import intraoral_photo  # noqa: E402


async def _create_database() -> None:
    connection = await asyncpg.connect(
        user=_base_url.username,
        password=_base_url.password,
        host=_base_url.host,
        port=_base_url.port,
        database=_base_url.database,
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", TEST_DATABASE
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{TEST_DATABASE}"')
    finally:
        await connection.close()


async def _create_schema() -> None:
    await _create_database()
    async with get_engine().begin() as connection:
        await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)


@pytest.fixture(scope="session", autouse=True)
def _schema():
    asyncio.run(_create_schema())


@pytest.fixture(autouse=True)
async def _clean_tables(_schema):
    yield
    async with get_engine().begin() as connection:
        await connection.execute(text("TRUNCATE users CASCADE"))


@pytest.fixture
async def session():
    async with get_sessionmaker()() as session:
        yield session


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


@pytest.fixture
async def seeded(session):
    await seed(session)


async def _login(client: AsyncClient, email: str) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def patient_headers(client, seeded):
    return await _login(client, DEMO_PATIENT_EMAIL)


@pytest.fixture
def login(client, seeded):
    async def _as(email: str) -> dict[str, str]:
        return await _login(client, email)

    return _as


@pytest.fixture
def upload(client, patient_headers):
    async def _upload(demo_case: str | None = None, image: bytes | None = None, **form):
        data = {**form}
        if demo_case:
            data["demo_case"] = demo_case
        return await client.post(
            "/api/v1/reports",
            headers=patient_headers,
            files={"image": ("photo.jpg", image or intraoral_photo(), "image/jpeg")},
            data=data,
        )

    return _upload
