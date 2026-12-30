from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


def client_with_database():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override_db():
        db = testing()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    return TestClient(app), engine


def cleanup(client, engine):
    client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def make_record(client, code, owner="Unassigned"):
    response = client.post("/api/records", json={
        "entity_type": "vehicles",
        "code": code,
        "name": f"Vehicle {code}",
        "owner": owner,
    })
    assert response.status_code == 201
    return response.json()


def test_bulk_owner_updates_records_versions_and_audit_events():
    client, engine = client_with_database()
    first = make_record(client, "OWN-101", "Dispatch")
    second = make_record(client, "OWN-102", "Workshop")

    response = client.post("/api/records/bulk-owner", json={
        "record_ids": [first["id"], second["id"]],
        "owner": "Fleet Control",
        "actor": "Operations Lead",
    })

    assert response.status_code == 200
    assert response.json() == {
        "updated": 2, "unchanged": 0, "owner": "Fleet Control"
    }
    assert client.get(f"/api/records/{first['id']}").json()["version"] == 2
    events = client.get("/api/activity", params={"action": "owner_changed"}).json()
    assert len(events) == 2
    assert all(event["actor"] == "Operations Lead" for event in events)
    cleanup(client, engine)


def test_bulk_owner_is_idempotent_for_records_already_assigned():
    client, engine = client_with_database()
    row = make_record(client, "OWN-103", "Fleet Control")

    response = client.post("/api/records/bulk-owner", json={
        "record_ids": [row["id"]], "owner": "Fleet Control"
    })

    assert response.status_code == 200
    assert response.json()["updated"] == 0
    assert response.json()["unchanged"] == 1
    assert client.get(f"/api/records/{row['id']}").json()["version"] == 1
    assert client.get("/api/activity", params={"action": "owner_changed"}).json() == []
    cleanup(client, engine)


def test_bulk_owner_rejects_duplicate_or_missing_ids_without_partial_updates():
    client, engine = client_with_database()
    row = make_record(client, "OWN-104", "Dispatch")

    duplicate = client.post("/api/records/bulk-owner", json={
        "record_ids": [row["id"], row["id"]], "owner": "Fleet Control"
    })
    missing = client.post("/api/records/bulk-owner", json={
        "record_ids": [row["id"], 99999], "owner": "Fleet Control"
    })

    assert duplicate.status_code == 400
    assert missing.status_code == 404
    assert client.get(f"/api/records/{row['id']}").json()["owner"] == "Dispatch"
    cleanup(client, engine)


def test_bulk_owner_rejects_blank_owner():
    client, engine = client_with_database()
    row = make_record(client, "OWN-105")

    response = client.post("/api/records/bulk-owner", json={
        "record_ids": [row["id"]], "owner": "   "
    })

    assert response.status_code == 400
    cleanup(client, engine)
