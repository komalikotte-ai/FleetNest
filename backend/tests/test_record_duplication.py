from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_duplicate_record_creates_clean_draft_and_audit_event():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    source = client.post("/api/records",json={
        "entity_type":"vehicles","code":"COPY-1","name":"Service truck",
        "category":"Truck","owner":"Workshop","status":"In Progress",
        "priority":"High","description":"Heavy service vehicle","due_date":"2027-01-15"
    })
    assert source.status_code == 201
    created = client.post(f"/api/records/{source.json()['id']}/duplicate",json={
        "new_code":"COPY-2","new_name":"Backup service truck","actor":"Fleet Lead"
    })
    assert created.status_code == 201
    data = created.json()
    assert data["code"] == "COPY-2" and data["name"] == "Backup service truck"
    assert data["owner"] == "Unassigned" and data["status"] == "Open"
    assert data["due_date"] is None and data["version"] == 1 and not data["archived"]
    assert client.get("/api/activity",params={"action":"duplicated"}).json()[0]["actor"] == "Fleet Lead"
    assert client.post(f"/api/records/{source.json()['id']}/duplicate",json={"new_code":"COPY-2"}).status_code == 409
    assert client.post("/api/records/99999/duplicate",json={"new_code":"COPY-3"}).status_code == 404
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
