import os
from datetime import UTC, datetime

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["DEMO_PASSWORD"] = "test-password"
os.environ["DEMO_MANAGER_EMAIL"] = "owner@demo-bistro.test"
os.environ["DEMO_SUPPLIER_EMAIL"] = "supplier@demo-bistro.test"
os.environ["APPROVAL_LINK_SECRET"] = "test-secret"
os.environ["CRON_SECRET"] = "cron-test"
os.environ["GEMINI_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.db import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import base  # noqa: E402
from app.services import common, google, mailer  # noqa: E402

SENT: list = []
SATURDAY = datetime(2026, 12, 12, 9, tzinfo=UTC)


class FixedClock(datetime):
    """Order sizes depend on the weekday, so every test runs as if it were the same Saturday."""

    @classmethod
    def now(cls, tz=None):
        return SATURDAY.astimezone(tz)


for module in (base, common, google):
    module.datetime = FixedClock


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = Session()
    from scripts.seed import load

    load(session)
    app.dependency_overrides[get_db] = lambda: session
    yield session
    app.dependency_overrides.clear()
    session.close()


@pytest.fixture(autouse=True)
def fake_mail(monkeypatch):
    SENT.clear()

    def transport(db, restaurant, email):
        SENT.append(email)
        return f"fake-{len(SENT)}"

    monkeypatch.setattr(mailer, "transport", transport)
    return SENT


@pytest.fixture
def client(db):
    return TestClient(app)


def login(client, email="manager@demo-bistro.test") -> dict:
    r = client.post("/v1/auth/login", json={"email": email, "password": "test-password"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
