from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_record_lookup_by_code_is_case_insensitive_and_includes_archived():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records", json={"entity_type":"vehicles","code":"LOOK-101","name":"Lookup vehicle"})
    assert created.status_code == 201
    record_id = created.json()["id"]
    found = client.get("/api/records/by-code/look-101")
    assert found.status_code == 200 and found.json()["id"] == record_id
    client.post(f"/api/records/{record_id}/archive")
    assert client.get("/api/records/by-code/LOOK-101").json()["archived"] is True
    assert client.get("/api/records/by-code/MISSING").status_code == 404
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)