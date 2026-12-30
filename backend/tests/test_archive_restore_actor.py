from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_archive_and_restore_events_capture_operator_identity():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records",json={"entity_type":"vehicles","code":"ARC-ACT","name":"Audit vehicle"})
    rid = created.json()["id"]
    assert client.post(f"/api/records/{rid}/archive",params={"actor":"Fleet Manager"}).status_code == 200
    assert client.post(f"/api/records/{rid}/restore",params={"actor":"Safety Officer"}).status_code == 200
    archived = client.get("/api/activity",params={"record_id":rid,"action":"archived"}).json()[0]
    restored = client.get("/api/activity",params={"record_id":rid,"action":"restored"}).json()[0]
    assert archived["actor"] == "Fleet Manager"
    assert restored["actor"] == "Safety Officer"
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
