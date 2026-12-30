from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def make_client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override():
        db = testing()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    return TestClient(app), engine


def test_patch_allows_valid_status_transition():
    client, engine = make_client()
    row = client.post("/api/records", json={
        "entity_type": "vehicles", "code": "PATCH-VALID", "name": "Service van", "status": "Open"
    }).json()
    response = client.patch(f"/api/records/{row['id']}", json={"status": "In Progress"})
    assert response.status_code == 200
    assert response.json()["status"] == "In Progress"
    client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def test_patch_rejects_invalid_status_transition_without_mutating_record():
    client, engine = make_client()
    row = client.post("/api/records", json={
        "entity_type": "vehicles", "code": "PATCH-INVALID", "name": "Service van", "status": "Open"
    }).json()
    response = client.patch(f"/api/records/{row['id']}", json={"status": "Approved"})
    assert response.status_code == 409
    assert client.get(f"/api/records/{row['id']}").json()["status"] == "Open"
    client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
