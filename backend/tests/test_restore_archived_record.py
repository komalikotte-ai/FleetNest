from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Activity


def make_client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override():
        db = testing()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    return TestClient(app), engine, testing


def test_restore_archived_record_and_write_audit_event():
    client, engine, testing = make_client()
    try:
        record = client.post("/api/records", json={
            "entity_type": "vehicles", "code": "RESTORE-1", "name": "Service van"
        }).json()
        assert client.post(f"/api/records/{record['id']}/archive").status_code == 200

        response = client.post(f"/api/records/{record['id']}/restore")
        assert response.status_code == 200
        assert response.json()["archived"] is False
        assert client.get(f"/api/records/{record['id']}").json()["archived"] is False

        with testing() as db:
            event = db.scalar(select(Activity).where(
                Activity.record_id == record["id"], Activity.action == "restored"
            ))
            assert event is not None
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)


def test_restore_rejects_active_record():
    client, engine, _ = make_client()
    try:
        record = client.post("/api/records", json={
            "entity_type": "drivers", "code": "RESTORE-2", "name": "Driver"
        }).json()
        response = client.post(f"/api/records/{record['id']}/restore")
        assert response.status_code == 409
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)


def test_restore_returns_404_for_missing_record():
    client, engine, _ = make_client()
    try:
        response = client.post("/api/records/99999/restore")
        assert response.status_code == 404
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
