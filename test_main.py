import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from database import get_session
from main import app


@pytest.fixture(name="client")
def client_fixture():
    # Use a temporary in-memory SQLite DB so tests never touch MySQL
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def get_session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_session_override
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_root(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Job Application Tracker API is running"}


def test_create_and_get_application(client: TestClient):
    payload = {
        "company": "Acme Corp",
        "role": "Backend Engineer Intern",
        "status": "applied",
        "job_url": "https://example.com/jobs/1",
        "notes": "Referred by alumni",
    }
    create_res = client.post("/applications", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["company"] == "Acme Corp"
    assert created["status"] == "applied"
    app_id = created["id"]

    get_res = client.get(f"/applications/{app_id}")
    assert get_res.status_code == 200
    assert get_res.json()["role"] == "Backend Engineer Intern"


def test_list_and_filter_applications(client: TestClient):
    client.post(
        "/applications",
        json={"company": "AlphaTech", "role": "Software Engineer", "status": "applied"},
    )
    client.post(
        "/applications",
        json={"company": "BetaSoft", "role": "QA Engineer", "status": "interviewing"},
    )

    all_res = client.get("/applications")
    assert all_res.status_code == 200
    assert len(all_res.json()) == 2

    filtered = client.get("/applications?status=interviewing")
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["company"] == "BetaSoft"


def test_update_application(client: TestClient):
    create_res = client.post(
        "/applications",
        json={"company": "Gamma Inc", "role": "Python Dev", "status": "applied"},
    )
    app_id = create_res.json()["id"]

    patch_res = client.patch(
        f"/applications/{app_id}",
        json={"status": "offer", "notes": "Received offer email"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "offer"
    assert patch_res.json()["notes"] == "Received offer email"


def test_delete_application(client: TestClient):
    create_res = client.post(
        "/applications",
        json={"company": "Delta Labs", "role": "DevOps Intern"},
    )
    app_id = create_res.json()["id"]

    del_res = client.delete(f"/applications/{app_id}")
    assert del_res.status_code == 204

    get_res = client.get(f"/applications/{app_id}")
    assert get_res.status_code == 404