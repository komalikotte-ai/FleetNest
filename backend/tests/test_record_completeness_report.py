from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_completeness_report_identifies_missing_operational_fields():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    complete = client.post("/api/records", json={
        "entity_type":"vehicles","code":"COMP-1","name":"Complete vehicle",
        "category":"Truck","owner":"Dispatch","description":"Assigned fleet vehicle","due_date":"2027-01-20"
    })
    incomplete = client.post("/api/records", json={
        "entity_type":"drivers","code":"COMP-2","name":"Incomplete driver","owner":"Unassigned"
    })
    assert complete.status_code == incomplete.status_code == 201
    data = client.get("/api/reports/completeness").json()
    assert data["total_records"] == 2
    assert data["complete_records"] == 1
    assert data["missing"]["owner"]["count"] == 1
    assert data["missing"]["description"]["count"] == 1
    assert data["missing"]["due_date"]["count"] == 1
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
