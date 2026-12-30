from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_driver_availability_report_counts_only_driver_records():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    for code, status in [("DRV-1","Active"),("DRV-2","Available"),("DRV-3","On Leave")]:
        response = client.post("/api/records",json={"entity_type":"drivers","code":code,"name":code,"status":status})
        assert response.status_code == 201
    client.post("/api/records",json={"entity_type":"vehicles","code":"DRV-4","name":"Not a driver","status":"Active"})
    data = client.get("/api/reports/driver-availability").json()
    assert data == {"total_drivers":3,"available":2,"unavailable":1,"by_status":{"Active":1,"Available":1,"On Leave":1}}
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
