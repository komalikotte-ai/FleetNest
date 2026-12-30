import csv
import io
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Activity


def test_activity_csv_export_filters_events_and_sanitizes_text():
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
        Activity(record_id=1,actor="Ops",action="updated",details="=HYPERLINK('x')"),
        Activity(record_id=2,actor="Workshop",action="commented",details="Service completed"),
    ])
    db.commit(); db.close()
    response = client.get("/api/activity/export.csv",params={"actor":"Ops"})
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 1
    assert rows[0]["actor"] == "Ops"
    assert rows[0]["details"].startswith("'=")
    assert client.get("/api/activity/export.csv",params={"action":"not-real"}).text.count("\n") == 1
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
