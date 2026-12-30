from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_record_creation_audit_event_uses_supplied_actor():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records",json={
        "entity_type":"vehicles","code":"CREATE-ACT","name":"Attributed vehicle","actor":"  Dispatch Lead  "
    })
    assert created.status_code == 201
    event = client.get("/api/activity",params={"record_id":created.json()["id"],"action":"created"}).json()[0]
    assert event["actor"] == "Dispatch Lead"
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
