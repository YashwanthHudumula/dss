"""
Integration tests for REST API endpoints.
Uses an in-memory SQLite DB via the conftest fixtures.
"""
import pytest
from datetime import datetime, timedelta, timezone


@pytest.mark.asyncio
async def test_health_check(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_list_vessels_empty(client):
    resp = await client.get("/api/v1/vessels")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_and_get_vessel(client):
    eta = (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat()
    payload = {
        "imo_number":   "9999001",
        "name":         "MV Test Ship",
        "loa_meters":   250.0,
        "beam_meters":  35.0,
        "draft_meters": 11.0,
        "cargo_type":   "container",
        "eta":          eta,
    }
    create_resp = await client.post("/api/v1/vessels", json=payload)
    assert create_resp.status_code == 201
    vessel = create_resp.json()
    assert vessel["imo_number"] == "9999001"
    assert vessel["status"] == "expected"

    get_resp = await client.get(f"/api/v1/vessels/{vessel['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "MV Test Ship"


@pytest.mark.asyncio
async def test_create_berth(client):
    payload = {
        "code":             "TEST01",
        "name":             "Test Berth",
        "length_meters":    300.0,
        "depth_meters":     14.0,
        "max_vessel_loa":   290.0,
        "max_vessel_draft": 13.0,
        "supported_cargo":  ["container"],
        "max_cranes":       2,
    }
    resp = await client.post("/api/v1/berths", json=payload)
    assert resp.status_code == 201
    berth = resp.json()
    assert berth["code"] == "TEST01"
    assert berth["is_active"] is True


@pytest.mark.asyncio
async def test_list_berths(client):
    resp = await client.get("/api/v1/berths")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_create_truck(client):
    payload = {
        "license_plate":      "TEST123",
        "carrier_name":       "Test Carrier",
        "driver_name":        "Test Driver",
        "weight_capacity_kg": 25000,
    }
    resp = await client.post("/api/v1/trucks", json=payload)
    assert resp.status_code == 201
    assert resp.json()["license_plate"] == "TEST123"


@pytest.mark.asyncio
async def test_truck_queue_endpoint(client):
    resp = await client.get("/api/v1/trucks/queue")
    assert resp.status_code == 200
    data = resp.json()
    assert "trucks_queued" in data
    assert "queue" in data


@pytest.mark.asyncio
async def test_create_crane(client):
    # First create a berth for the crane to be home at
    berth_resp = await client.post("/api/v1/berths", json={
        "code": "CB01", "name": "Crane Berth",
        "length_meters": 300, "depth_meters": 14,
        "max_vessel_loa": 290, "max_vessel_draft": 13,
        "supported_cargo": ["container"], "max_cranes": 3,
    })
    assert berth_resp.status_code == 201
    berth_id = berth_resp.json()["id"]

    crane_resp = await client.post("/api/v1/cranes", json={
        "code":          "STS-TEST",
        "name":          "Test STS Crane",
        "crane_type":    "sts",
        "home_berth_id": berth_id,
        "moves_per_hour": 28,
    })
    assert crane_resp.status_code == 201
    assert crane_resp.json()["status"] == "available"


@pytest.mark.asyncio
async def test_vessel_not_found(client):
    resp = await client.get("/api/v1/vessels/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_conflict_scan_returns_list(client):
    resp = await client.get("/api/v1/berths/allocations/conflicts/scan")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
