import io
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_csv_import_preview_rejects_more_than_5000_rows():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    csv_text = "entity_type,code,name\n" + "".join(
        f"vehicles,ROW-{index},Vehicle {index}\n" for index in range(5001)
    )
    response = client.post("/api/reports/import.csv/preview",files={"file":("large.csv",io.BytesIO(csv_text.encode()),"text/csv")})
    assert response.status_code == 413
    assert "5000" in response.json()["detail"]
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
