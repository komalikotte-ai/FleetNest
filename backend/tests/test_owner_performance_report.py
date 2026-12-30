from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_owner_performance_groups_active_completed_and_overdue_records():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    items = [
        {"code":"PERF-1","owner":"Dispatch","status":"Open","due_date":(date.today()-timedelta(days=1)).isoformat()},
        {"code":"PERF-2","owner":"Dispatch","status":"Completed"},
        {"code":"PERF-3","owner":"Workshop","status":"In Progress"},
    ]
    for item in items:
        response = client.post("/api/records", json={"entity_type":"vehicles","name":item["code"],**item})
        assert response.status_code == 201
    data = client.get("/api/reports/owner-performance").json()
    dispatch = next(item for item in data if item["owner"] == "Dispatch")
    assert dispatch == {"owner":"Dispatch","active":1,"completed":1,"overdue":1,"total":2}
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
