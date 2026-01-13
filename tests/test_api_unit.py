from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient


def test_api_weather_shape_and_pagination(client: TestClient, seed_observation):
    seed_observation(
        station_id="S1",
        obs_date=date(1985, 1, 1),
        max_temp_c=10.0,
        min_temp_c=0.0,
        precip_mm=10.0,
        source_file="S1.txt",
    )

    r = client.get("/api/weather?limit=10&offset=0")
    assert r.status_code == 200
    body = r.json()

    assert "meta" in body
    assert body["meta"]["total"] >= 1
    assert body["meta"]["limit"] == 10
    assert body["meta"]["offset"] == 0
    assert "items" in body
    assert isinstance(body["items"], list)


def test_api_rejects_invalid_date_range(client: TestClient):
    r = client.get("/api/weather?date_from=1985-01-02&date_to=1985-01-01")
    assert r.status_code == 400


def test_api_stats_rejects_invalid_year_range(client: TestClient):
    r = client.get("/api/weather/stats?year_from=2000&year_to=1999")
    assert r.status_code == 400
