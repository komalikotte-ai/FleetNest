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


def test_bulk_archive_archives_records_and_reports_already_archived():
    client, engine = make_client()
    try:
        first = client.post("/api/records", json={"entity_type":"vehicles","code":"BA-1","name":"Van"}).json()
        second = client.post("/api/records", json={"entity_type":"drivers","code":"BA-2","name":"Driver"}).json()
        client.post(f"/api/records/{second['id']}/archive")
        response = client.post("/api/records/bulk-archive", json=[first["id"], second["id"]])
        assert response.status_code == 200
        assert response.json() == {"archived": 1, "already_archived": 1}
        assert client.get(f"/api/records/{first['id']}").json()["archived"] is True
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)


def test_bulk_archive_rejects_duplicates_and_missing_records():
    client, engine = make_client()
    try:
        response = client.post("/api/records/bulk-archive", json=[1, 1])
        assert response.status_code == 400
        response = client.post("/api/records/bulk-archive", json=[999])
        assert response.status_code == 404
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
