from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


def test_bulk_comments_adds_comment_and_activity_to_each_record():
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
    ids = []
    for code in ("NOTE-101", "NOTE-102"):
        response = client.post("/api/records", json={
            "entity_type": "vehicles", "code": code, "name": code
        })
        assert response.status_code == 201
        ids.append(response.json()["id"])

    response = client.post("/api/records/bulk-comments", json={
        "record_ids": ids, "author": "Fleet Lead", "body": "Inspection documents uploaded."
    })
    assert response.status_code == 201
    assert response.json()["created"] == 2
    for record_id in ids:
        comments = client.get(f"/api/records/{record_id}/comments").json()
        assert len(comments) == 1
        assert comments[0]["body"] == "Inspection documents uploaded."
        assert comments[0]["author"] == "Fleet Lead"

    assert len(client.get("/api/activity", params={"action": "commented"}).json()) == 2
    duplicate = client.post("/api/records/bulk-comments", json={
        "record_ids": [ids[0], ids[0]], "body": "Duplicate target"
    })
    missing = client.post("/api/records/bulk-comments", json={
        "record_ids": [ids[0], 99999], "body": "Missing target"
    })
    assert duplicate.status_code == 400
    assert missing.status_code == 404

    client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
