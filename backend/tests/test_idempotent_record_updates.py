from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_empty_and_unchanged_updates_do_not_increment_version_or_audit():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records",json={"entity_type":"vehicles","code":"NOOP-1","name":"No-op truck"})
    rid = created.json()["id"]
    baseline_events = len(client.get("/api/activity",params={"record_id":rid}).json())
    empty = client.patch(f"/api/records/{rid}",json={"expected_version":1})
    unchanged = client.patch(f"/api/records/{rid}",json={"expected_version":1,"name":"No-op truck"})
    assert empty.status_code == unchanged.status_code == 200
    assert client.get(f"/api/records/{rid}").json()["version"] == 1
    assert len(client.get("/api/activity",params={"record_id":rid}).json()) == baseline_events
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
