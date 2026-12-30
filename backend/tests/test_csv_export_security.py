from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


def make_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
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


def test_csv_export_prefixes_formula_like_text():
    client, engine = make_client()
    try:
        response = client.post("/api/records", json={
            "entity_type": "vehicles",
            "code": "CSV-SAFE-1",
            "name": "=HYPERLINK(\"https://example.com\",\"open\")",
            "owner": "  @SUM(1,1)",
            "description": "+cmd|' /C calc'!A0",
        })
        assert response.status_code == 201

        exported = client.get("/api/reports/export.csv")
        assert exported.status_code == 200
        assert "'=HYPERLINK(" in exported.text
        assert "'  @SUM(1,1)" in exported.text
        assert "'+cmd|" in exported.text
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)


def test_csv_export_leaves_normal_text_unchanged():
    client, engine = make_client()
    try:
        client.post("/api/records", json={
            "entity_type": "drivers",
            "code": "CSV-SAFE-2",
            "name": "Alex Morgan",
            "owner": "Fleet Operations",
        })
        exported = client.get("/api/reports/export.csv")
        assert "Alex Morgan" in exported.text
        assert "Fleet Operations" in exported.text
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
