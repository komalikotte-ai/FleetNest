from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_record_list_validates_created_date_range():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/records",json={"entity_type":"vehicles","code":"DATE-1","name":"Date filter"})
    assert created.status_code == 201
    today = date.today().isoformat()
    yesterday = (date.today()-timedelta(days=1)).isoformat()
    assert len(client.get("/api/records",params={"created_after":today,"created_before":today}).json()) == 1
    assert client.get("/api/records",params={"created_after":today,"created_before":yesterday}).status_code == 400
    assert client.get("/api/records",params={"created_after":"not-a-date"}).status_code == 422
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
