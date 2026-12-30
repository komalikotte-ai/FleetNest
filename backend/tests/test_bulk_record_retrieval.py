from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_bulk_get_returns_records_in_requested_order_and_validates_ids():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    ids = []
    for code in ("BGET-1","BGET-2"):
        response = client.post("/api/records",json={"entity_type":"vehicles","code":code,"name":code})
        assert response.status_code == 201
        ids.append(response.json()["id"])
    response = client.post("/api/records/bulk-get",json=[ids[1],ids[0]])
    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [ids[1],ids[0]]
    assert client.post("/api/records/bulk-get",json=[ids[0],ids[0]]).status_code == 400
    assert client.post("/api/records/bulk-get",json=[ids[0],99999]).status_code == 404
    assert client.post("/api/records/bulk-get",json=[]).status_code == 400
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
