from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Notification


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


def test_mark_all_notifications_read_only_updates_unread_items():
    client, engine, testing = make_client()
    try:
        with testing() as db:
            db.add_all([
                Notification(title="One", message="First", read=False),
                Notification(title="Two", message="Second", read=False),
                Notification(title="Three", message="Third", read=True),
            ])
            db.commit()
        response = client.post("/api/notifications/read-all")
        assert response.status_code == 200
        assert response.json() == {"updated": 2}
        with testing() as db:
            rows = db.scalars(select(Notification)).all()
            assert all(row.read for row in rows)
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)


def test_mark_all_notifications_read_is_idempotent():
    client, engine, _ = make_client()
    try:
        assert client.post("/api/notifications/read-all").json() == {"updated": 0}
        assert client.post("/api/notifications/read-all").json() == {"updated": 0}
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
