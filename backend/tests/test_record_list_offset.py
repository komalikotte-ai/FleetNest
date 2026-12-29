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
def test_record_list_supports_offset(client):
    make(client, "OFFSET-QA-1")
    make(client, "OFFSET-QA-2")
    first = client.get("/api/records", params={"q":"OFFSET-QA", "limit":1, "offset":0}).json()
    second = client.get("/api/records", params={"q":"OFFSET-QA", "limit":1, "offset":1}).json()
    assert len(first) == len(second) == 1
    assert first[0]["id"] != second[0]["id"]
