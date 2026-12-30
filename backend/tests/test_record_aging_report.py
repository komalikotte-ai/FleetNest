from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


def test_aging_report_classifies_due_dates_and_excludes_archived_records():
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
    cases = [
        ("AGE-1", (date.today() - timedelta(days=1)).isoformat(), "overdue"),
        ("AGE-2", date.today().isoformat(), "due_today"),
        ("AGE-3", (date.today() + timedelta(days=5)).isoformat(), "due_within_7_days"),
        ("AGE-4", (date.today() + timedelta(days=20)).isoformat(), "due_within_30_days"),
        ("AGE-5", (date.today() + timedelta(days=60)).isoformat(), "due_later"),
        ("AGE-6", None, "no_due_date"),
    ]
    for code, due_date, _ in cases:
        result = client.post("/api/records", json={
            "entity_type": "vehicles", "code": code, "name": code, "due_date": due_date
        })
        assert result.status_code == 201
    archived = client.post("/api/records", json={
        "entity_type": "vehicles", "code": "AGE-7", "name": "Archived", "due_date": date.today().isoformat()
    }).json()
    client.post(f"/api/records/{archived['id']}/archive")

    response = client.get("/api/reports/aging")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 6
    assert data["counts"] == {
        "overdue": 1, "due_today": 1, "due_within_7_days": 1,
        "due_within_30_days": 1, "due_later": 1, "no_due_date": 1,
    }
    assert client.get("/api/reports/aging", params={"entity_type": "aircraft"}).status_code == 400

    client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
