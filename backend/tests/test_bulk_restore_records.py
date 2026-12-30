from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_bulk_restore_restores_archived_records_and_is_idempotent():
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
    for code in ("REST-1","REST-2"):
        row = client.post("/api/records",json={"entity_type":"vehicles","code":code,"name":code})
        ids.append(row.json()["id"])
    client.post(f"/api/records/{ids[0]}/archive")
    restored = client.post("/api/records/bulk-restore",json=ids,params={"actor":"Fleet Admin"})
    assert restored.status_code == 200
    assert restored.json() == {"restored":1,"already_active":1}
    assert client.get(f"/api/records/{ids[0]}").json()["archived"] is False
    repeat = client.post("/api/records/bulk-restore",json=ids)
    assert repeat.json() == {"restored":0,"already_active":2}
    assert client.post("/api/records/bulk-restore",json=[ids[0],ids[0]]).status_code == 400
    assert client.post("/api/records/bulk-restore",json=[ids[0],99999]).status_code == 404
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
