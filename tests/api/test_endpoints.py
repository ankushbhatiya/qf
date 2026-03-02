import pytest
from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

def test_get_strategies():
    response = client.get("/api/strategies")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    
    # Ensure MomentumStrategy is in the list
    strategy_names = [s.get("name") for s in data]
    assert "MomentumStrategy" in strategy_names

def test_backtest_invalid_payload():
    response = client.post("/api/backtest", json={
        # Missing required fields like strategy_name, etc.
        "universe_name": "StaticUniverse"
    })
    # FastAPI automatically validates missing query/body parameters
    assert response.status_code == 422

# Testing actual backtest endpoint requires real or mocked orchestrator.
# We will do a basic test for discovery endpoints.

def test_get_universes():
    response = client.get("/api/universes")
    assert response.status_code == 200
    data = response.json()
    assert len(data) > 0
    names = [u.get("name") for u in data]
    assert "SP500Historical" in names
    assert "StaticUniverse" in names
