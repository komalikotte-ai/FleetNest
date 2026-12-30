from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_entity_overview_report_groups_counts_and_risk_by_type():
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
        ("ENT-1","vehicles","Open","Critical",(date.today()-timedelta(days=1)).isoformat()),
        ("ENT-2","vehicles","Completed","Normal",None),
        ("ENT-3","drivers","Active","High",None),
    ]
    for code, entity, status, priority, due_date in items:
        response = client.post("/api/records",json={
            "entity_type":entity,"code":code,"name":code,"status":status,
            "priority":priority,"due_date":due_date,
        })
        assert response.status_code == 201
    data = client.get("/api/reports/entity-overview").json()
    assert data == [
        {"entity_type":"drivers","total":1,"overdue":0,"completed":0,"high_priority":1},
        {"entity_type":"vehicles","total":2,"overdue":1,"completed":1,"high_priority":1},
    ]
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
