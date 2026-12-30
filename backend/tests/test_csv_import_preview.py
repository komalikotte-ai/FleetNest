import io

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Record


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
    return TestClient(app), engine, testing


def test_import_preview_reports_valid_and_invalid_rows_without_writing():
    client, engine, testing = make_client()
    try:
        csv_data = "entity_type,code,name,due_date\nvehicles,PREVIEW-1,Van,2026-12-31\nunknown,PREVIEW-2,Invalid,\n"
        response = client.post(
            "/api/reports/import.csv/preview",
            files={"file": ("fleet.csv", io.BytesIO(csv_data.encode()), "text/csv")},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["valid_count"] == 1
        assert body["error_count"] == 1
        with testing() as db:
            assert db.scalar(select(func.count()).select_from(Record)) == 0
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)


def test_import_preview_detects_duplicate_codes_inside_file():
    client, engine, _ = make_client()
    try:
        csv_data = "entity_type,code,name\nvehicles,DUP-1,Van A\nvehicles,DUP-1,Van B\n"
        response = client.post(
            "/api/reports/import.csv/preview",
            files={"file": ("fleet.csv", io.BytesIO(csv_data.encode()), "text/csv")},
        )
        assert response.status_code == 200
        assert response.json()["valid_count"] == 1
        assert "already exists" in response.json()["errors"][0]["error"]
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
