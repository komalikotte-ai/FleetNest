from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_saved_filter_endpoint_returns_matching_records():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    for code, entity, status, name in [
        ("SFLT-1","vehicles","Open","North truck"),
        ("SFLT-2","vehicles","Completed","South truck"),
        ("SFLT-3","drivers","Open","North driver"),
    ]:
        response = client.post("/api/records",json={"entity_type":entity,"code":code,"status":status,"name":name})
        assert response.status_code == 201
    saved = client.post("/api/saved-filters",json={"name":"Open north vehicles","entity_type":"vehicles","status":"Open","query":"North"})
    assert saved.status_code == 201
    response = client.get(f"/api/saved-filters/{saved.json()['id']}/records")
    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["records"][0]["code"] == "SFLT-1"
    assert client.get("/api/saved-filters/999/records").status_code == 404
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
