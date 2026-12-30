import csv
import io
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_csv_export_supports_search_and_optional_archived_records():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    first = client.post("/api/records",json={"entity_type":"vehicles","code":"CSVX-1","name":"North truck"})
    second = client.post("/api/records",json={"entity_type":"vehicles","code":"CSVX-2","name":"South truck"})
    assert first.status_code == second.status_code == 201
    client.post(f"/api/records/{second.json()['id']}/archive")
    active = client.get("/api/reports/export.csv",params={"q":"North"})
    active_rows = list(csv.DictReader(io.StringIO(active.text)))
    assert len(active_rows) == 1 and active_rows[0]["code"] == "CSVX-1"
    archived = client.get("/api/reports/export.csv",params={"q":"South","include_archived":"true"})
    archived_rows = list(csv.DictReader(io.StringIO(archived.text)))
    assert len(archived_rows) == 1 and archived_rows[0]["code"] == "CSVX-2"
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
