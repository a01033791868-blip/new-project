import os

# Force isolated test DB unless caller explicitly overrides.
os.environ["DATABASE_URL"] = os.getenv("PYTEST_DATABASE_URL", "sqlite:////tmp/furniture_test.db")
os.environ["NEWS_SYNC_ON_STARTUP"] = "false"
os.environ["NEWS_SYNC_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.db.base import Base
from app.db.migrations import run_schema_migrations
from app.db.session import engine
from app.main import app, initialize_database


@pytest.fixture(scope="session", autouse=True)
def prepare_test_database():
    # Start each pytest session from a clean schema for deterministic results.
    Base.metadata.drop_all(bind=engine)
    initialize_database()
    run_schema_migrations(engine)
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
