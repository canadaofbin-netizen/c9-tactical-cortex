from __future__ import annotations

import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.grid_adapter import GRIDEsportsAdapter, VALORANT_SERIES_STATE_GQL, is_mobility_or_self_ability
from app.main import app
from app.map_geometry import MAP_TOPOLOGIES
from app.data.vct_grid_dataset import TEAMS_METADATA, build_bundled_ability_casts
from app.utility_inference import infer_utility_landing


def test_grid_adapter_headers_and_mode() -> None:
    offline_adapter = GRIDEsportsAdapter(api_key="", auto_discover_stl=False)
    assert offline_adapter.stl_data_dir is None
    assert "SCHEMA_MODELED_PRO_TACTICAL_BASELINE" in offline_adapter.connection_mode
    assert "x-api-key" not in offline_adapter.build_graphql_headers()
    with pytest.raises(PermissionError):
        offline_adapter.fetch_live_series_list()

    live_adapter = GRIDEsportsAdapter(api_key="test_grid_token_123", auto_discover_stl=False)
    assert "LIVE_GRID_GRAPHQL_KEY_ACTIVE" in live_adapter.connection_mode
    assert live_adapter.build_graphql_headers()["x-api-key"] == "test_grid_token_123"
    assert "seriesState" in VALORANT_SERIES_STATE_GQL


def test_grid_jsonl_supplement_gap_exceeded_and_rollbacks(tmp_path: Path) -> None:
    envelopes = [
        {"id": "env_0", "seriesId": "s_test", "occurredAt": "2026-12-01T17:55:00.000Z", "events": [{"id": "g_bad_ev", "type": "player-used-ability", "seriesState": {"games": [{"id": "abandoned_game_1", "map": {"name": "Bind"}}]}, "actor": {"id": "p_tenz", "state": {"name": "bang", "teamId": "SEN", "side": "attacker", "agent": "Omen", "game": {"position": {"x": -2490, "y": 2610}}}}, "target": {"id": "dark-cover", "state": {"name": "Dark Cover"}}}]},
        {"id": "env_rb", "seriesId": "s_test", "occurredAt": "2026-12-01T17:56:00.000Z", "events": [{"id": "rb_1", "type": "series-!started-game", "target": {"id": "abandoned_game_1"}}]},
        {"id": "env_1", "seriesId": "s_test", "occurredAt": "2026-12-01T18:00:00.000Z", "events": [{"id": "r4", "type": "game-started-round", "seriesState": {"games": [{"id": "valid_game_2", "map": {"name": "Bind"}}]}, "target": {"state": {"sequenceNumber": 4, "map": "Bind"}}}]},
        {"id": "env_2", "seriesId": "s_test", "occurredAt": "2026-12-01T18:00:02.000Z", "events": [{"id": "b1", "type": "player-purchased-item", "actor": {"state": {"name": "zekken", "teamId": "SEN", "side": "defender"}}, "target": {"state": {"name": "Vandal"}}}]},
        {"id": "env_3", "seriesId": "s_test", "occurredAt": "2026-12-01T18:00:03.000Z", "events": [{"id": "u1", "type": "player-!purchased-item", "actor": {"state": {"name": "zekken", "teamId": "SEN", "side": "defender"}}, "target": {"state": {"name": "Vandal"}}}]},
        {"id": "env_4", "seriesId": "s_test", "occurredAt": "2026-12-01T18:00:05.000Z", "events": [{"id": "b2", "type": "player-purchased-item", "actor": {"state": {"name": "zekken", "teamId": "SEN", "side": "defender"}}, "target": {"state": {"name": "Operator"}}}]},
        {"id": "env_5", "seriesId": "s_test", "occurredAt": "2026-12-01T18:00:25.000Z", "events": [{"id": "evt_ab_gap", "type": "player-used-ability", "actor": {"id": "p_tenz", "state": {"name": "bang", "teamId": "SEN", "side": "attacker", "agent": "Omen", "game": {"position": {"x": -2490, "y": 2610}}}}, "target": {"id": "dark-cover", "state": {"name": "Dark Cover"}}}]},
        {"id": "env_6", "seriesId": "s_test", "occurredAt": "2026-12-01T18:00:27.800Z", "events": [{"id": "evt_k1", "type": "player-killed-player", "actor": {"state": {"name": "zekken", "teamId": "SEN"}}, "target": {"state": {"game": {"position": {"x": -3260, "y": -2890}}}}}]},
    ]
    supplements = [
        {
            "grid_event_id": "evt_ab_gap",
            "in_grid": True,
            "ability": "dark-cover",
            "quality": "gap_exceeded",
            "interpolated": {"position": {"x": 5500.0, "y": 5500.0, "z": 0.0}, "view": {"x": 1.0, "y": 0.0, "z": 0.0}},
            "frame_before": {"offset_ms": -80, "position": {"x": -2490.0, "y": 2610.0, "z": 120.0}, "view": {"x": -0.14, "y": -0.99, "z": 0.0}},
            "frame_after": {"offset_ms": 9800, "position": {"x": 5500.0, "y": 5500.0, "z": 0.0}, "view": {"x": 1.0, "y": 0.0, "z": 0.0}},
        }
    ]
    ev_path = tmp_path / "events.jsonl"
    sp_path = tmp_path / "supp.jsonl"
    ev_path.write_text("\n".join(json.dumps(e) for e in envelopes), encoding="utf-8")
    sp_path.write_text("\n".join(json.dumps(s) for s in supplements), encoding="utf-8")

    adapter = GRIDEsportsAdapter(api_key="", auto_discover_stl=False)
    casts, inventories = adapter.parse_grid_jsonl_feed(ev_path, sp_path, default_map="Bind")

    # Verify abandoned_game_1 cast was rolled back by `series-!started-game` and Vandal was rolled back by `player-!purchased-item`
    assert inventories[(4, "zekken")] == ["Operator"]
    assert len(casts) == 1
    cast = casts[0]
    assert cast.event_id == "evt_ab_gap"
    assert cast.cast_origin.x < 35.0
    assert cast.aim_direction_deg is not None
    assert len(cast.subsequent_engagements) == 1

    inferred = infer_utility_landing(cast)
    assert inferred.primary_callout in ("B Elbow", "B Garden Choke", "B Site Tube")


def test_c9_h2_session_valid_gate_rejects_invalid_series(tmp_path: Path) -> None:
    # Build minimal mock STL_DATA_DIR with one valid series and one session_valid=False series
    (tmp_path / "val").mkdir()
    (tmp_path / "meta").mkdir()
    (tmp_path / "val" / "series.csv").write_text("series_id,teams\n999001,A vs B\n999002,C vs D\n", encoding="utf-8")
    (tmp_path / "meta" / "games.csv").write_text(
        "title,series_id,game_id,map,team1_name,team2_name,session,session_valid\n"
        "val,999001,g_ok,ascent,Cloud9,Sentinels,1,True\n"
        "val,999002,g_bad,bind,Cloud9,NRG,1,False\n",
        encoding="utf-8",
    )
    mock_adapter = GRIDEsportsAdapter(stl_data_dir=tmp_path)
    assert mock_adapter.validate_series_is_valid("999001") == {"g_ok"}
    with pytest.raises(ValueError, match="session_valid=False"):
        mock_adapter.stream_starter_series(series_id="999002", map_filter="Bind")


def test_real_stl_starter_cloud9_vct_and_cloud9_gc_if_mounted() -> None:
    adapter = GRIDEsportsAdapter()
    if adapter.stl_data_dir is None:
        pytest.skip("STL_DATA_DIR not present in this test environment")

    # 1. Verify invalidated series 2855902 is blocked by C9-H2 session_valid gate (both direct & HTTP 422)
    with pytest.raises(ValueError, match="rejected by C9-H2"):
        adapter.stream_starter_series(series_id="2855902", map_filter="Ascent")

    client = TestClient(app)
    bad_resp = client.get("/api/grid/stream-real-series?series_id=2855902&map_name=Ascent")
    assert bad_resp.status_code == 422

    # 2. Verify featured real series includes BOTH Cloud9 (VCT Americas) and Cloud9 GC (Game Changers)
    featured = adapter.list_featured_real_series(limit=16)
    all_matchups = " | ".join(item["matchup"] for item in featured)
    assert "Cloud9 (" in all_matchups
    assert "Cloud9 GC" in all_matchups

    # 3. Verify real in-memory economy + ability cast extraction for Cloud9 (C9), Cloud9 GC (C9_GC), and G2 Esports
    for tid, mname in (("C9", "Lotus"), ("C9_GC", "Haven"), ("G2", "Ascent")):
        econ_rounds = adapter.get_economy_rounds(tid, mname)  # type: ignore[arg-type]
        assert len(econ_rounds) >= 20
        assert econ_rounds[0].series_id.isdigit()  # Proves real GRID numeric series_id from STL_DATA_DIR!

        casts = adapter.get_ability_casts(tid, mname)  # type: ignore[arg-type]
        assert len(casts) >= 15
        assert casts[0].series_id.isdigit()
        assert all(c.map_name == mname for c in casts)
        assert all(not is_mobility_or_self_ability(c.ability_name) for c in casts)


def test_consistent_single_map_5agent_rosters_and_ascent_sightline_geometry() -> None:
    # 1. Verify no player switches agents within a single-map series across all teams & maps
    for tid in TEAMS_METADATA:
        for mname in MAP_TOPOLOGIES:
            casts = build_bundled_ability_casts(tid, mname)  # type: ignore[arg-type]
            agents_by_player: dict[str, set[str]] = {}
            for c in casts:
                agents_by_player.setdefault(c.player_name, set()).add(c.agent)
            assert all(len(ags) == 1 for ags in agents_by_player.values())

    # 2. Verify Yoru Gatecrash / Jett Tailwind are excluded from thrown utility landing inference
    assert is_mobility_or_self_ability("gatecrash") is True
    assert is_mobility_or_self_ability("tailwind") is True
    assert is_mobility_or_self_ability("dark-cover") is False

    # 3. Verify Ascent A-Main Op lane holder sits at A-Heaven Rafters (77, 16) blocked by A Heaven Rafters smoke
    ascent_lanes = {ln.id: ln for ln in MAP_TOPOLOGIES["Ascent"].op_lanes}
    amain_lane = ascent_lanes["ascent_op_amain"]
    assert amain_lane.holder_origin.y <= 18.0
    assert amain_lane.counter_smoke_callout == "A Heaven Rafters"

