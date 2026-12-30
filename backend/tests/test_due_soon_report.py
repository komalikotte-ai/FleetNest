from datetime import date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


def test_due_soon_report_returns_only_nonterminal_records_in_window():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db = testing()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    cases = [
        ("SOON-1",date.today().isoformat(),"Open"),
        ("SOON-2",(date.today()+timedelta(days=5)).isoformat(),"In Progress"),
        ("SOON-3",(date.today()+timedelta(days=20)).isoformat(),"Open"),
        ("SOON-4",date.today().isoformat(),"Completed"),
    ]
    for code,due_date,status in cases:
        response = client.post("/api/records",json={"entity_type":"vehicles","code":code,"name":code,"due_date":due_date,"status":status})
        assert response.status_code == 201
    data = client.get("/api/reports/due-soon",params={"days":7}).json()
    assert data["total"] == 2
    assert [row["code"] for row in data["items"]] == ["SOON-1","SOON-2"]
    assert client.get("/api/reports/due-soon",params={"days":91}).status_code == 422
    assert client.get("/api/reports/due-soon",params={"entity_type":"aircraft"}).status_code == 400
    client.close(); app.dependency_overrides.clear(); Base.metadata.drop_all(engine)
