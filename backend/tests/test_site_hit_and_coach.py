from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_and_dashboard_bundle_all_maps() -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    for map_name in ("Bind", "Ascent", "Haven", "Lotus"):
        resp = client.get(f"/api/dashboard?team_id=SEN&map_name={map_name}&reference_team_id=C9")
        assert resp.status_code == 200
        bundle = resp.json()
        assert bundle["selected_map"] == map_name
        assert len(bundle["timeout_callouts"]) == 4
        assert len(bundle["inferred_cast_events"]) >= 15
        for card in bundle["timeout_callouts"]:
            assert len(card["headline_5s"]) >= 30
            assert len(card["c9_counter_action"]) >= 20


def test_site_hit_and_fake_conditioning_detection() -> None:
    resp = client.post(
        "/api/site-hit/predict",
        json={
            "team_id": "FNC",
            "map_name": "Haven",
            "buy_tier": "rifle",
            "observed_cues": ["Early C-Long Smoke + Drone with 1 player only"],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert sum(data["site_probabilities"].values()) == pytest.approx(1.0, abs=0.02)
    assert data["fake_probability"] >= 0.55
    assert "HOLD ANCHORS" in data["coach_rotation_call"]


def test_tendency_comparison_and_sample_grid_feed_endpoint() -> None:
    comp = client.get("/api/tendencies/compare?primary_team_id=PRX&reference_team_id=C9&map_name=Lotus")
    assert comp.status_code == 200
    comp_data = comp.json()
    assert len(comp_data["deltas"]) == 6
    assert len(comp_data["exploitable_gaps"]) >= 1

    feed_resp = client.get("/api/grid/sample-feed-verify")
    assert feed_resp.status_code == 200
    feed_data = feed_resp.json()
    assert feed_data["parsed_cast_count"] == 1
    assert feed_data["resolved_buy_inventories"]["round_4_zekken"] == ["Operator"]
