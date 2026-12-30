from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_status_summary_counts_active_records_and_percentages():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    for code, status in [("STAT-1", "Open"), ("STAT-2", "Open"), ("STAT-3", "Completed")]:
        response = client.post("/api/records", json={"entity_type":"vehicles","code":code,"name":code,"status":status})
        assert response.status_code == 201
    archived = client.post("/api/records", json={"entity_type":"vehicles","code":"STAT-4","name":"Archived"}).json()
    client.post(f"/api/records/{archived['id']}/archive")
    data = client.get("/api/reports/status-summary").json()
    assert data["total"] == 3
    assert data["statuses"] == [
        {"status":"Open","count":2,"percentage":66.67},
        {"status":"Completed","count":1,"percentage":33.33},
    ]
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)