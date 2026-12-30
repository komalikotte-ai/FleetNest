from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_record_update_audit_event_uses_supplied_actor():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records",json={"entity_type":"vehicles","code":"ACT-1","name":"Actor truck"})
    rid = created.json()["id"]
    response = client.patch(f"/api/records/{rid}",json={"expected_version":1,"actor":"  Fleet Supervisor  ","owner":"Dispatch"})
    assert response.status_code == 200
    event = client.get("/api/activity",params={"record_id":rid,"action":"updated"}).json()[0]
    assert event["actor"] == "Fleet Supervisor"
    assert "owner" in event["details"]
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
