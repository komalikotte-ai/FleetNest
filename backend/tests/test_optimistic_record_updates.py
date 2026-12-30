from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_record_update_rejects_stale_expected_version():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records",json={"entity_type":"vehicles","code":"VER-1","name":"Versioned vehicle"})
    assert created.status_code == 201
    rid = created.json()["id"]
    first = client.patch(f"/api/records/{rid}",json={"expected_version":1,"name":"Updated once"})
    assert first.status_code == 200 and first.json()["version"] == 2
    stale = client.patch(f"/api/records/{rid}",json={"expected_version":1,"name":"Stale overwrite"})
    assert stale.status_code == 409
    current = client.get(f"/api/records/{rid}").json()
    assert current["name"] == "Updated once" and current["version"] == 2
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
