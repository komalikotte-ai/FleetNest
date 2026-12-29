import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app

@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override():
        db = Testing()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    test_client = TestClient(app)
    yield test_client
    test_client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()

def create_record(client, code="QA-100", **overrides):
    payload = {"entity_type": "vehicles", "code": code, "name": "QA vehicle"}
    payload.update(overrides)
    response = client.post("/api/records", json=payload)
    assert response.status_code == 201
    return response.json()

def test_records_can_be_filtered_by_entity_type(client):
    create_record(client, "VH-QA-1", entity_type="vehicles")
    create_record(client, "DRV-QA-1", entity_type="drivers")
    response = client.get("/api/records", params={"entity_type": "drivers", "q": "DRV-QA-1"})
    assert response.status_code == 200
    assert [row["entity_type"] for row in response.json()] == ["drivers"]
