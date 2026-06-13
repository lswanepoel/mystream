"""Integration tests using TestClient against a fresh in-memory DB."""
import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, create_engine, Session

# Use in-memory SQLite for tests
import os
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("VOYAGE_API_KEY", "")

from sqlalchemy.pool import StaticPool

import backend.models  # noqa: F401 — register all models

# StaticPool forces all connections to share the same in-memory DB instance
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def override_get_session():
    with Session(test_engine) as session:
        yield session


@pytest.fixture(autouse=True)
def setup_db():
    SQLModel.metadata.create_all(test_engine)
    yield
    SQLModel.metadata.drop_all(test_engine)


@pytest.fixture()
def client():
    from backend.main import app
    from backend.database import get_session
    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


def _register(client, email="a@test.com", password="pass123"):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": password, "role": "both"})
    assert r.status_code == 200, r.text
    return r.json()


def _auth(client, email="a@test.com", password="pass123"):
    data = _register(client, email, password)
    return data["api_key"]


def test_register_and_login(client):
    data = _register(client)
    assert "api_key" in data
    assert data["balance_cents"] == 0

    r = client.post("/api/v1/auth/login", json={"email": "a@test.com", "password": "pass123"})
    assert r.status_code == 200
    assert r.json()["api_key"] == data["api_key"]


def test_register_duplicate_email(client):
    _register(client)
    r = client.post("/api/v1/auth/register", json={"email": "a@test.com", "password": "x"})
    assert r.status_code == 409


def test_wallet_topup(client):
    key = _auth(client)
    r = client.post("/api/v1/wallet/topup", json={"amount_dollars": 10}, headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 200
    assert r.json()["balance_cents"] == 1000

    r2 = client.get("/api/v1/wallet/balance", headers={"Authorization": f"Bearer {key}"})
    assert r2.json()["balance_cents"] == 1000


def test_publish_agent(client):
    key = _auth(client)
    r = client.post("/api/v1/agents", json={
        "name": "Test Agent",
        "agent_type": "skill",
        "skill_tags": ["python"],
        "system_prompt": "You are a tester.",
        "floor_price_per_mtoken": 3000,
    }, headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Test Agent"
    assert data["skill_tags"] == ["python"]
    assert data["floor_price_per_mtoken"] == 3000
    return data["id"]


def test_marketplace_listing(client):
    key = _auth(client)
    client.post("/api/v1/agents", json={
        "name": "Market Agent",
        "agent_type": "skill",
        "skill_tags": ["test"],
        "system_prompt": "test",
        "floor_price_per_mtoken": 2000,
    }, headers={"Authorization": f"Bearer {key}"})

    r = client.get("/api/v1/marketplace")
    assert r.status_code == 200
    listings = r.json()
    assert len(listings) == 1
    assert listings[0]["agent"]["name"] == "Market Agent"


def test_marketplace_tag_filter(client):
    key = _auth(client)
    for name, tag in [("A", "python"), ("B", "sql")]:
        client.post("/api/v1/agents", json={
            "name": name, "agent_type": "skill", "skill_tags": [tag],
            "system_prompt": "x", "floor_price_per_mtoken": 3000,
        }, headers={"Authorization": f"Bearer {key}"})

    r = client.get("/api/v1/marketplace?tag=python")
    names = [l["agent"]["name"] for l in r.json()]
    assert "A" in names
    assert "B" not in names


def test_bid_below_floor_returns_409(client):
    key = _auth(client)
    # Topup so balance isn't the issue
    client.post("/api/v1/wallet/topup", json={"amount_dollars": 100}, headers={"Authorization": f"Bearer {key}"})
    # Create agent
    agent_r = client.post("/api/v1/agents", json={
        "name": "Floor Test", "agent_type": "skill", "skill_tags": [],
        "system_prompt": "x", "floor_price_per_mtoken": 5000,
    }, headers={"Authorization": f"Bearer {key}"})
    agent_id = agent_r.json()["id"]

    # Bid below floor
    r = client.post("/api/v1/jobs", json={
        "input_prompt": "hello",
        "agent_id": agent_id,
        "max_bid_per_mtoken": 3000,
    }, headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 409
    assert r.json()["detail"]["error"] == "bid_below_floor"


def test_insufficient_balance_returns_402(client):
    key = _auth(client)
    # No topup → balance = 0
    agent_r = client.post("/api/v1/agents", json={
        "name": "Balance Test", "agent_type": "skill", "skill_tags": [],
        "system_prompt": "x", "floor_price_per_mtoken": 3000,
    }, headers={"Authorization": f"Bearer {key}"})
    agent_id = agent_r.json()["id"]

    r = client.post("/api/v1/jobs", json={
        "input_prompt": "hello", "agent_id": agent_id, "max_bid_per_mtoken": 5000,
    }, headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 402
    assert r.json()["detail"]["error"] == "insufficient_balance"


def test_project_creation_and_agent_add(client):
    key = _auth(client)
    # Create agent
    agent_r = client.post("/api/v1/agents", json={
        "name": "Proj Agent", "agent_type": "skill", "skill_tags": [],
        "system_prompt": "x", "floor_price_per_mtoken": 3000,
    }, headers={"Authorization": f"Bearer {key}"})
    agent_id = agent_r.json()["id"]

    # Create project
    proj_r = client.post("/api/v1/projects", json={"name": "Test Pipeline"}, headers={"Authorization": f"Bearer {key}"})
    assert proj_r.status_code == 200
    proj_id = proj_r.json()["id"]

    # Add agent to project
    pa_r = client.post(f"/api/v1/projects/{proj_id}/agents", json={
        "agent_id": agent_id, "position": 0, "max_bid_per_mtoken": 5000,
    }, headers={"Authorization": f"Bearer {key}"})
    assert pa_r.status_code == 200

    # Get project — should have 1 agent
    get_r = client.get(f"/api/v1/projects/{proj_id}", headers={"Authorization": f"Bearer {key}"})
    assert len(get_r.json()["agents"]) == 1


def test_job_creates_steps_for_project(client):
    key = _auth(client)
    client.post("/api/v1/wallet/topup", json={"amount_dollars": 100}, headers={"Authorization": f"Bearer {key}"})

    agent_r = client.post("/api/v1/agents", json={
        "name": "Step Agent", "agent_type": "skill", "skill_tags": [],
        "system_prompt": "x", "floor_price_per_mtoken": 3000,
    }, headers={"Authorization": f"Bearer {key}"})
    agent_id = agent_r.json()["id"]

    proj_r = client.post("/api/v1/projects", json={"name": "Multi-step"}, headers={"Authorization": f"Bearer {key}"})
    proj_id = proj_r.json()["id"]

    client.post(f"/api/v1/projects/{proj_id}/agents", json={
        "agent_id": agent_id, "position": 0, "max_bid_per_mtoken": 5000,
    }, headers={"Authorization": f"Bearer {key}"})

    # Create job via project
    job_r = client.post("/api/v1/jobs", json={
        "input_prompt": "test", "project_id": proj_id,
    }, headers={"Authorization": f"Bearer {key}"})
    assert job_r.status_code == 200
    job = job_r.json()
    assert len(job["steps"]) == 1
    assert job["steps"][0]["bid_price_per_mtoken"] == 5000
