from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


def test_owner_workload_groups_active_records_and_sorts_by_volume():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override_db():
        db = testing()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    past = (date.today() - timedelta(days=2)).isoformat()
    records = [
        {"entity_type": "vehicles", "code": "LOAD-1", "name": "Truck one", "owner": "Dispatch", "priority": "Critical", "due_date": past},
        {"entity_type": "drivers", "code": "LOAD-2", "name": "Driver two", "owner": "Dispatch"},
        {"entity_type": "trips", "code": "LOAD-3", "name": "Trip three", "owner": "Workshop"},
    ]
    created = [client.post("/api/records", json=record) for record in records]
    assert all(response.status_code == 201 for response in created)
    client.post(f"/api/records/{created[2].json()['id']}/archive")

    response = client.get("/api/reports/owner-workload")
    assert response.status_code == 200
    data = response.json()
    assert [item["owner"] for item in data] == ["Dispatch"]
    assert data[0]["total"] == 2
    assert data[0]["overdue"] == 1
    assert data[0]["high_priority"] == 1
    assert data[0]["by_status"] == {"Open": 2}

    client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
