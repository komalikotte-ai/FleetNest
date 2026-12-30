from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import Comment


def test_record_comments_support_limit_offset_and_stable_order():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records",json={"entity_type":"vehicles","code":"COMM-1","name":"Comment truck"})
    rid = created.json()["id"]
    db = testing()
    db.add_all([Comment(record_id=rid,author="A",body="First"),Comment(record_id=rid,author="B",body="Second"),Comment(record_id=rid,author="C",body="Third")])
    db.commit(); db.close()
    first = client.get(f"/api/records/{rid}/comments",params={"limit":2})
    second = client.get(f"/api/records/{rid}/comments",params={"limit":2,"offset":2})
    assert [row["body"] for row in first.json()] == ["First","Second"]
    assert [row["body"] for row in second.json()] == ["Third"]
    assert client.get(f"/api/records/{rid}/comments",params={"limit":0}).status_code == 422
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
