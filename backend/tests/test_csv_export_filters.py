from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app

def setup():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override():
        db = factory()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override
    return TestClient(app), engine

def test_csv_export_filters_entity_and_status():
    client, engine = setup()
    try:
        for entity, code, status in [("vehicles","FLT-V1","Open"),("drivers","FLT-D1","Open"),("vehicles","FLT-V2","In Progress")]:
            response = client.post("/api/records", json={"entity_type":entity,"code":code,"name":code,"status":status})
            assert response.status_code == 201
        response = client.get("/api/reports/export.csv", params={"entity_type":"vehicles","status":"Open"})
        assert response.status_code == 200
        assert "FLT-V1" in response.text and "FLT-D1" not in response.text and "FLT-V2" not in response.text
        assert client.get("/api/reports/export.csv", params={"entity_type":"aircraft"}).status_code == 400
    finally:
        client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
