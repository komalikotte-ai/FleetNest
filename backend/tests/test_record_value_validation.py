from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_record_create_and_update_reject_unknown_status_and_priority():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    bad_status = client.post("/api/records",json={"entity_type":"vehicles","code":"VAL-1","name":"Bad status","status":"Flying"})
    bad_priority = client.post("/api/records",json={"entity_type":"vehicles","code":"VAL-2","name":"Bad priority","priority":"Urgent"})
    assert bad_status.status_code == 400
    assert bad_priority.status_code == 400
    created = client.post("/api/records",json={"entity_type":"vehicles","code":"VAL-3","name":"Valid record"})
    assert created.status_code == 201
    record_id = created.json()["id"]
    invalid_update = client.patch(f"/api/records/{record_id}",json={"priority":"Urgent"})
    assert invalid_update.status_code == 409
    assert client.get(f"/api/records/{record_id}").json()["priority"] == "Normal"
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
