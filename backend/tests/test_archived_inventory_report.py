from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_archived_inventory_report_groups_archived_records_only():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    first = client.post("/api/records",json={"entity_type":"vehicles","code":"ARC-1","name":"Archived truck"})
    second = client.post("/api/records",json={"entity_type":"drivers","code":"ARC-2","name":"Archived driver"})
    active = client.post("/api/records",json={"entity_type":"vehicles","code":"ARC-3","name":"Active truck"})
    for response in (first,second):
        assert response.status_code == 201
        client.post(f"/api/records/{response.json()['id']}/archive")
    assert active.status_code == 201
    data = client.get("/api/reports/archived-records").json()
    assert data["total_archived"] == 2
    assert data["by_entity"] == {"drivers":1,"vehicles":1}
    assert len(data["items"]) == 2
    assert all(row["archived"] for row in data["items"])
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
