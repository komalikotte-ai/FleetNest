from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_saved_filter_validates_entity_status_and_case_insensitive_name():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    created = client.post("/api/saved-filters",json={"name":"Urgent vehicles","entity_type":"vehicles","status":"Open","query":"  truck  "})
    assert created.status_code == 201
    assert created.json()["query"] == "truck"
    assert client.post("/api/saved-filters",json={"name":"urgent VEHICLES"}).status_code == 400
    assert client.post("/api/saved-filters",json={"name":"Bad entity","entity_type":"aircraft"}).status_code == 400
    assert client.post("/api/saved-filters",json={"name":"Bad status","status":"Flying"}).status_code == 400
    assert client.post("/api/saved-filters",json={"name":"   "}).status_code == 400
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
