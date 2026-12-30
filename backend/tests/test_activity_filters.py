from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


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
    return TestClient(app), engine


def test_activity_feed_filters_by_record_action_and_actor():
    client, engine = make_client()
    try:
        row = client.post("/api/records", json={
            "entity_type": "vehicles", "code": "ACT-FILTER-1", "name": "Van"
        }).json()
        client.post(f"/api/records/{row['id']}/comments", json={
            "author": "Alex Operator", "body": "Inspection scheduled"
        })
        response = client.get("/api/activity", params={
            "record_id": row["id"], "action": "commented", "actor": "alex"
        })
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["actor"] == "Alex Operator"
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)


def test_activity_feed_supports_offset_pagination():
    client, engine = make_client()
    try:
        for index in range(3):
            client.post("/api/records", json={
                "entity_type": "vehicles", "code": f"ACT-PAGE-{index}", "name": f"Van {index}"
            })
        first = client.get("/api/activity", params={"limit": 2, "offset": 0}).json()
        second = client.get("/api/activity", params={"limit": 2, "offset": 2}).json()
        assert len(first) == 2
        assert len(second) == 1
        assert first[0]["id"] != second[0]["id"]
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
