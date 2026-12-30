from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_bulk_due_date_updates_versions_and_audit_history():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    ids = []
    for code in ("DUE-101", "DUE-102"):
        row = client.post("/api/records", json={"entity_type":"vehicles","code":code,"name":code})
        assert row.status_code == 201
        ids.append(row.json()["id"])
    response = client.patch("/api/records/bulk-due-date", json={
        "record_ids": ids, "due_date": "2027-02-15", "actor": "Planner"
    })
    assert response.status_code == 200
    assert response.json()["updated"] == 2
    assert all(client.get(f"/api/records/{rid}").json()["version"] == 2 for rid in ids)
    assert len(client.get("/api/activity", params={"action":"due_date_changed"}).json()) == 2
    invalid = client.patch("/api/records/bulk-due-date", json={"record_ids":ids,"due_date":"2027-02-30"})
    duplicate = client.patch("/api/records/bulk-due-date", json={"record_ids":[ids[0],ids[0]],"due_date":None})
    missing = client.patch("/api/records/bulk-due-date", json={"record_ids":[ids[0],99999],"due_date":None})
    assert invalid.status_code == 422
    assert duplicate.status_code == 400
    assert missing.status_code == 404
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
