from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Notification


def test_bulk_notification_read_is_idempotent_and_validates_ids():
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
    first = Notification(title="First",message="Unread",read=False)
    second = Notification(title="Second",message="Already read",read=True)
    db.add_all([first,second]); db.commit(); db.refresh(first); db.refresh(second)
    ids=[first.id,second.id]; db.close()
    response = client.post("/api/notifications/bulk-read",json=ids)
    assert response.status_code == 200
    assert response.json() == {"updated":1,"already_read":1}
    assert client.post("/api/notifications/bulk-read",json=ids).json() == {"updated":0,"already_read":2}
    assert client.post("/api/notifications/bulk-read",json=[ids[0],ids[0]]).status_code == 400
    assert client.post("/api/notifications/bulk-read",json=[ids[0],99999]).status_code == 404
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
