from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_record_creation_trims_strings_and_rejects_case_variant_code():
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
        "entity_type":" vehicles ","code":" TRIM-1 ","name":"  Service van  ",
        "owner":" Dispatch ","description":"  Assigned vehicle  "
    })
    assert created.status_code == 201
    assert created.json()["code"] == "TRIM-1"
    assert created.json()["name"] == "Service van"
    assert created.json()["owner"] == "Dispatch"
    assert created.json()["description"] == "Assigned vehicle"
    duplicate = client.post("/api/records",json={
        "entity_type":"vehicles","code":"trim-1","name":"Duplicate"
    })
    assert duplicate.status_code == 400
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
