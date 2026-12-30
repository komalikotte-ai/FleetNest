import io
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_csv_preview_flags_case_variant_duplicate_codes():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    csv_text = "entity_type,code,name\nvehicles,Dupe-1,First\nvehicles,dupe-1,Second\n"
    response = client.post("/api/reports/import.csv/preview",files={"file":("duplicates.csv",io.BytesIO(csv_text.encode()),"text/csv")})
    assert response.status_code == 200
    data = response.json()
    assert data["valid_count"] == 1 and data["error_count"] == 1
    assert "already exists" in data["errors"][0]["error"]
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
