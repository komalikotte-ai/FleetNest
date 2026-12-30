from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_trip_pipeline_report_counts_trip_statuses_only():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    for code, entity, status in [
        ("TRP-1","trips","Planned"),("TRP-2","trips","In Transit"),
        ("TRP-3","trips","Completed"),("TRP-4","trips","Blocked"),
        ("TRP-5","vehicles","Planned"),
    ]:
        response = client.post("/api/records",json={"entity_type":entity,"code":code,"name":code,"status":status})
        assert response.status_code == 201
    data = client.get("/api/reports/trip-pipeline").json()
    assert data == {
        "total_trips":4,"planned":1,"in_transit":1,"completed":1,"blocked":1,
        "by_status":{"Blocked":1,"Completed":1,"In Transit":1,"Planned":1},
    }
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
