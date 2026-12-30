from fastapi.testclient import TestClient
from app.main import app


def test_metadata_exposes_supported_entities_statuses_and_priorities():
    client = TestClient(app)
    response = client.get("/api/meta")
    assert response.status_code == 200
    data = response.json()
    assert data["entities"] == ["vehicles","drivers","trips","workorders","fuel_logs"]
    assert "Completed" in data["statuses"]
    assert data["priorities"] == ["Low","Normal","High","Critical"]
