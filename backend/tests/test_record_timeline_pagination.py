from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Activity


def test_record_timeline_supports_pagination_and_missing_record_check():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records",json={"entity_type":"vehicles","code":"TIME-1","name":"Timeline truck"})
    rid = created.json()["id"]
    db = testing()
    db.add_all([Activity(record_id=rid,action="one",details="1"),Activity(record_id=rid,action="two",details="2"),Activity(record_id=rid,action="three",details="3")])
    db.commit(); db.close()
    first = client.get(f"/api/records/{rid}/timeline",params={"limit":2})
    second = client.get(f"/api/records/{rid}/timeline",params={"limit":2,"offset":2})
    assert len(first.json()) == 2 and len(second.json()) == 1
    assert client.get("/api/records/99999/timeline").status_code == 404
    assert client.get(f"/api/records/{rid}/timeline",params={"limit":0}).status_code == 422
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
