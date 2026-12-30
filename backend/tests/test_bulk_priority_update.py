from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_bulk_priority_updates_records_and_audit_events():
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
    for code in ("PRIO-1","PRIO-2"):
        row = client.post("/api/records", json={"entity_type":"vehicles","code":code,"name":code})
        assert row.status_code == 201
        ids.append(row.json()["id"])
    response = client.patch("/api/records/bulk-priority", json={"record_ids":ids,"priority":"Critical","actor":"Safety Lead"})
    assert response.status_code == 200 and response.json()["updated"] == 2
    assert all(client.get(f"/api/records/{rid}").json()["priority"] == "Critical" for rid in ids)
    assert len(client.get("/api/activity", params={"action":"priority_changed"}).json()) == 2
    assert client.patch("/api/records/bulk-priority", json={"record_ids":ids,"priority":"Urgent"}).status_code == 400
    assert client.patch("/api/records/bulk-priority", json={"record_ids":[ids[0],99999],"priority":"High"}).status_code == 404
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
