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
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override
    c = TestClient(app)
    yield c
    c.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()

def make(client, code, **extra):
    data = {"entity_type":"vehicles","code":code,"name":"QA fleet record"}
    data.update(extra)
    response = client.post("/api/records", json=data)
    assert response.status_code == 201
    return response.json()
def test_saved_filter_can_be_created_and_listed(client):
    created = client.post("/api/saved-filters", json={"name":"Available vehicles","entity_type":"vehicles","status":"Available"})
    assert created.status_code == 201
    filters = client.get("/api/saved-filters").json()
    assert any(item["name"] == "Available vehicles" and item["status"] == "Available" for item in filters)
