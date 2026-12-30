from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


def test_allowed_transitions_returns_domain_options():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override_db():
        db = testing()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records", json={
        "entity_type": "vehicles", "code": "FLOW-101", "name": "Workflow vehicle", "status": "Open"
    })
    assert created.status_code == 201
    record_id = created.json()["id"]

    response = client.get(f"/api/records/{record_id}/allowed-transitions")
    assert response.status_code == 200
    assert response.json() == {
        "record_id": record_id,
        "current_status": "Open",
        "allowed_transitions": ["Submitted", "In Progress", "Blocked", "On Hold"],
    }
    assert client.get("/api/records/99999/allowed-transitions").status_code == 404

    client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
