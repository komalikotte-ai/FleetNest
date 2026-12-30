from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Activity


def test_activity_feed_supports_date_range_filters():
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
    db.add(Activity(actor="Planner",action="planned",details="Trip planned"))
    db.commit(); db.close()
    today = date.today().isoformat()
    yesterday = (date.today()-timedelta(days=1)).isoformat()
    assert len(client.get("/api/activity",params={"created_after":today,"created_before":today}).json()) == 1
    assert client.get("/api/activity",params={"created_after":today,"created_before":yesterday}).status_code == 400
    assert client.get("/api/activity",params={"created_after":"bad-date"}).status_code == 422
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
