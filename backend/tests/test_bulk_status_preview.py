from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_bulk_status_preview_reports_invalid_rows_without_writing():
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
    for code, status in [("PRE-1","Open"),("PRE-2","Completed")]:
        row = client.post("/api/records",json={"entity_type":"vehicles","code":code,"name":code,"status":status})
        ids.append(row.json()["id"])
    response = client.post("/api/records/bulk-status/preview",json={"record_ids":ids,"status":"In Progress"})
    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is False and data["valid_count"] == 1 and data["invalid_count"] == 1
    assert all(client.get(f"/api/records/{rid}").json()["status"] == status for rid,status in zip(ids,["Open","Completed"]))
    assert client.post("/api/records/bulk-status/preview",json={"record_ids":[ids[0],ids[0]],"status":"In Progress"}).status_code == 400
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
