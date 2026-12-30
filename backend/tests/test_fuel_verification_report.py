from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_fuel_verification_report_groups_fuel_log_statuses():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    for code, status in [("FUEL-1","Recorded"),("FUEL-2","Verified"),("FUEL-3","Rejected")]:
        response = client.post("/api/records",json={"entity_type":"fuel_logs","code":code,"name":code,"status":status})
        assert response.status_code == 201
    client.post("/api/records",json={"entity_type":"vehicles","code":"FUEL-4","name":"Not fuel"})
    data = client.get("/api/reports/fuel-verification").json()
    assert data == {
        "total_fuel_logs":3,"verified_or_approved":1,"pending_verification":1,
        "rejected":1,"by_status":{"Recorded":1,"Rejected":1,"Verified":1},
    }
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
