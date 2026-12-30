from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_maintenance_schedule_groups_workorders_by_due_date():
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
        ("MNT-1",(date.today()-timedelta(days=1)).isoformat(),"Open"),
        ("MNT-2",date.today().isoformat(),"Open"),
        ("MNT-3",(date.today()+timedelta(days=5)).isoformat(),"Scheduled"),
        ("MNT-4",(date.today()+timedelta(days=30)).isoformat(),"Open"),
        ("MNT-5",None,"Open"),
    ]
    for code, due_date, status in cases:
        response = client.post("/api/records",json={"entity_type":"workorders","code":code,"name":code,"due_date":due_date,"status":status})
        assert response.status_code == 201
    data = client.get("/api/reports/maintenance-schedule").json()
    assert data["total_workorders"] == 5
    assert data["counts"] == {"overdue":1,"due_today":1,"due_soon":1,"scheduled_later":1,"unscheduled":1}
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
