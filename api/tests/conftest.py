import os

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql://gst@localhost:5440/gst_test")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["GEMINI_API_KEY"] = ""

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def tables():
    assert engine.url.database.endswith("_test"), "refusing to wipe a database that is not a test database"
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def empty_tables(tables):
    yield
    app.dependency_overrides.clear()
    with engine.begin() as c:
        c.execute(text("DELETE FROM workspace; DELETE FROM daily_usage; DELETE FROM person_usage"))


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def visitor(client):
    """A client that already has its own workspace."""
    return new_visitor()


def new_visitor() -> TestClient:
    c = TestClient(app, client=("203.0.113.1", 50000))  # a real-looking address, the same for every test visitor
    c.headers["X-Workspace"] = c.post("/api/workspaces").json()["token"]
    return c
