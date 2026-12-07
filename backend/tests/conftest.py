import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.db.session import create_all_tables
from app.main import create_app


@pytest.fixture(scope="session", autouse=True)
async def setup_test_db():
    settings = get_settings()
    assert settings.database_url.startswith("sqlite")
    await create_all_tables()


@pytest.fixture
async def client():
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
