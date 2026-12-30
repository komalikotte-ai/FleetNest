from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Notification


def test_notification_inbox_supports_limit_offset_and_unread_filter():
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
    db.add_all([
        Notification(title="One",message="First",read=False),
        Notification(title="Two",message="Second",read=True),
        Notification(title="Three",message="Third",read=False),
    ])
    db.commit(); db.close()
    first_page = client.get("/api/notifications",params={"limit":2})
    second_page = client.get("/api/notifications",params={"limit":2,"offset":2})
    unread = client.get("/api/notifications",params={"unread_only":"true","limit":10})
    assert first_page.status_code == second_page.status_code == 200
    assert len(first_page.json()) == 2 and len(second_page.json()) == 1
    assert len(unread.json()) == 2 and all(not row["read"] for row in unread.json())
    assert client.get("/api/notifications",params={"limit":0}).status_code == 422
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
