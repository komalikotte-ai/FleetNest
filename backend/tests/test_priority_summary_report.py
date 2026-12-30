from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_priority_summary_reports_overdue_and_completed_counts():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    cases = [
        {"code":"PRI-1","priority":"Critical","due_date":(date.today()-timedelta(days=1)).isoformat()},
        {"code":"PRI-2","priority":"Critical","status":"Completed"},
        {"code":"PRI-3","priority":"Low"},
    ]
    for item in cases:
        response = client.post("/api/records", json={"entity_type":"vehicles","name":item["code"],**item})
        assert response.status_code == 201
    data = client.get("/api/reports/priority-summary").json()
    critical = next(item for item in data["priorities"] if item["priority"] == "Critical")
    assert critical == {"priority":"Critical","total":2,"overdue":1,"completed":1}
    assert data["total"] == 3
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)