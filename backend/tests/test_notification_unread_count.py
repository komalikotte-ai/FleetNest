from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Notification


def test_unread_count_changes_when_notification_is_marked_read():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    db = testing()
    first = Notification(title="Service due", message="Vehicle service is due", read=False)
    second = Notification(title="Trip update", message="Trip has changed", read=True)
    db.add_all([first, second]); db.commit(); db.refresh(first); first_id = first.id; db.close()
    assert client.get("/api/notifications/unread-count").json() == {"unread":1}
    assert client.post(f"/api/notifications/{first_id}/read").status_code == 200
    assert client.get("/api/notifications/unread-count").json() == {"unread":0}
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)