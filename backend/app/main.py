from __future__ import annotations

import json
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .coach_brief import compare_team_tendencies, generate_5s_coach_timeout_cards
from .data.vct_grid_dataset import MAP_EARLY_CUES, TEAMS_METADATA
from .grid_adapter import GRIDEsportsAdapter
from .map_geometry import MAP_TOPOLOGIES, get_map_topology
from .models import (
    EconomyBuyPredictionRequest,
    EconomyBuyPredictionResponse,
    GridAbilityCastEvent,
    InferredUtilityLanding,
    MapName,
    ScoutingDashboardBundle,
    SiteHitPredictionRequest,
    SiteHitPredictionResponse,
    TendencyComparisonResponse,
)
from .operator_economy import build_operator_trigger_profile, predict_round_economy_buy
from .site_hit_predictor import predict_site_hit_and_fake
from .utility_inference import (
    infer_batch_utility_landings,
    infer_utility_landing,
    summarize_utility_hotspots,
)

app = FastAPI(
    title="Cloud9 Tactical Cortex — VALORANT Category 1 Scouting & Coach API",
    version="1.1.0",
    description=(
        "Cloud9 x JetBrains Hackathon Category 1 backend: GRID Esports telemetry adapter "
        "(live GraphQL + official stl-hackathon-2026-grid-starter .jsonl.zst streamer), "
        "Bayesian spatial utility landing zone inference, Operator/Outlaw economy trigger profiler, "
        "early-round site-hit/fake predictor, and 5-second tactical timeout callout generator."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

adapter = GRIDEsportsAdapter()


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "c9-tactical-cortex-api",
        "grid_mode": adapter.connection_mode,
        "stl_starter_mounted": adapter.stl_data_dir is not None,
        "maps": list(MAP_TOPOLOGIES.keys()),
        "teams": adapter.list_teams(),
    }


@app.get("/api/grid/featured-series")
def list_featured_grid_series() -> Dict[str, Any]:
    series = adapter.list_featured_real_series(limit=12)
    return {
        "stl_starter_mounted": adapter.stl_data_dir is not None,
        "count": len(series),
        "series": series,
    }


@app.get("/api/grid/stream-real-series")
def stream_real_grid_series(
    series_id: str = Query(default="2775984", description="Official GRID series_id (e.g. 2775984 Sentinels vs Cloud9)"),
    map_name: Optional[MapName] = Query(default="Ascent", description="Target VALORANT map within series"),
    max_casts: int = Query(default=40, ge=5, le=120),
) -> Dict[str, Any]:
    try:
        casts = adapter.stream_starter_series(series_id=series_id, map_filter=map_name, max_casts=max_casts)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    inferred = infer_batch_utility_landings(casts)
    effective_map: MapName = map_name or (casts[0].map_name if casts else "Ascent")
    hotspots = summarize_utility_hotspots(inferred, map_name=effective_map)
    return {
        "series_id": series_id,
        "map_name": effective_map,
        "streamed_cast_count": len(inferred),
        "inferred_cast_events": [item.model_dump() for item in inferred],
        "utility_hotspots": [h.model_dump() for h in hotspots],
    }


@app.get("/api/dashboard", response_model=ScoutingDashboardBundle)
def get_scouting_dashboard(
    team_id: str = Query(default="SEN", description="Scouted opponent team ID (SEN, PRX, FNC, C9)"),
    map_name: MapName = Query(default="Bind", description="VALORANT map name"),
    reference_team_id: str = Query(default="C9", description="Comparison benchmark team ID"),
) -> ScoutingDashboardBundle:
    if team_id not in TEAMS_METADATA:
        raise HTTPException(status_code=404, detail=f"Unknown team_id '{team_id}'")

    topo = get_map_topology(map_name)
    raw_casts = adapter.get_ability_casts(team_id=team_id, map_name=map_name)
    inferred_casts = infer_batch_utility_landings(raw_casts)
    hotspots = summarize_utility_hotspots(inferred_casts, map_name=map_name)

    rounds = adapter.get_economy_rounds(team_id=team_id, map_name=map_name)
    op_profile = build_operator_trigger_profile(team_id=team_id, map_name=map_name, rounds=rounds)

    default_buy = predict_round_economy_buy(
        EconomyBuyPredictionRequest(
            team_id=team_id,
            map_name=map_name,
            round_number=6,
            side="Defense",
            primary_player_bank=5150,
            team_avg_bank=4450,
            loss_streak=0,
            post_timeout=False,
        ),
        profile=op_profile,
    )

    default_site = predict_site_hit_and_fake(
        SiteHitPredictionRequest(team_id=team_id, map_name=map_name, buy_tier="rifle", observed_cues=[]),
        rounds=rounds,
    )

    timeout_cards = generate_5s_coach_timeout_cards(
        map_name=map_name,
        op_profile=op_profile,
        hotspots=hotspots,
        site_pred=default_site,
        sample_rounds=len(rounds),
    )

    effective_ref = reference_team_id if reference_team_id in TEAMS_METADATA else "C9"
    if effective_ref == team_id:
        effective_ref = "G2" if team_id == "C9" else "C9"

    comparison = compare_team_tendencies(
        primary_team_id=team_id,
        reference_team_id=effective_ref,
        map_name=map_name,
    )

    available_cues = [str(item["cue"]) for item in MAP_EARLY_CUES[map_name]]

    return ScoutingDashboardBundle(
        grid_connection_mode=adapter.connection_mode,
        grid_supported_endpoints=adapter.supported_endpoints,
        selected_team_id=team_id,
        selected_team_name=TEAMS_METADATA[team_id]["team_name"],
        selected_map=map_name,
        available_teams=adapter.list_teams(),
        available_maps=list(MAP_TOPOLOGIES.keys()),
        map_topology=topo,
        timeout_callouts=timeout_cards,
        inferred_cast_events=inferred_casts,
        utility_hotspots=hotspots,
        operator_profile=op_profile,
        default_buy_prediction=default_buy,
        default_site_prediction=default_site,
        available_early_cues=available_cues,
        tendency_comparison=comparison,
    )


@app.post("/api/utility/infer", response_model=InferredUtilityLanding)
def infer_single_cast_endpoint(cast: GridAbilityCastEvent) -> InferredUtilityLanding:
    return infer_utility_landing(cast)


@app.post("/api/economy/predict", response_model=EconomyBuyPredictionResponse)
def predict_economy_endpoint(req: EconomyBuyPredictionRequest) -> EconomyBuyPredictionResponse:
    if req.team_id not in TEAMS_METADATA:
        raise HTTPException(status_code=404, detail=f"Unknown team_id '{req.team_id}'")
    rounds = adapter.get_economy_rounds(team_id=req.team_id, map_name=req.map_name)
    profile = build_operator_trigger_profile(team_id=req.team_id, map_name=req.map_name, rounds=rounds)
    return predict_round_economy_buy(req, profile=profile)


@app.post("/api/site-hit/predict", response_model=SiteHitPredictionResponse)
def predict_site_hit_endpoint(req: SiteHitPredictionRequest) -> SiteHitPredictionResponse:
    if req.team_id not in TEAMS_METADATA:
        raise HTTPException(status_code=404, detail=f"Unknown team_id '{req.team_id}'")
    rounds = adapter.get_economy_rounds(team_id=req.team_id, map_name=req.map_name)
    return predict_site_hit_and_fake(req, rounds=rounds)


@app.get("/api/tendencies/compare", response_model=TendencyComparisonResponse)
def compare_tendencies_endpoint(
    primary_team_id: str = Query(default="SEN"),
    reference_team_id: str = Query(default="C9"),
    map_name: MapName = Query(default="Bind"),
) -> TendencyComparisonResponse:
    if primary_team_id not in TEAMS_METADATA or reference_team_id not in TEAMS_METADATA:
        raise HTTPException(status_code=404, detail="Unknown team_id in comparison request")
    return compare_team_tendencies(primary_team_id, reference_team_id, map_name)


@app.get("/api/grid/sample-feed-verify")
def verify_synthetic_grid_contract() -> Dict[str, Any]:
    """Self-test endpoint verifying GRID JSONL + supplement schema without storing proprietary .jsonl files on disk."""
    envelopes = [
        {"id": "e1", "seriesId": "synthetic_verify", "occurredAt": "2026-12-01T18:00:00.000Z", "events": [{"id": "r4", "type": "game-started-round", "target": {"id": "round_4", "state": {"sequenceNumber": 4, "map": "Bind"}}}]},
        {"id": "e2", "seriesId": "synthetic_verify", "occurredAt": "2026-12-01T18:00:02.000Z", "events": [{"id": "b1", "type": "player-purchased-item", "actor": {"state": {"name": "zekken", "teamId": "SEN", "side": "defender"}}, "target": {"state": {"name": "Vandal"}}}]},
        {"id": "e3", "seriesId": "synthetic_verify", "occurredAt": "2026-12-01T18:00:03.000Z", "events": [{"id": "u1", "type": "player-!purchased-item", "actor": {"state": {"name": "zekken", "teamId": "SEN", "side": "defender"}}, "target": {"state": {"name": "Vandal"}}}]},
        {"id": "e4", "seriesId": "synthetic_verify", "occurredAt": "2026-12-01T18:00:05.000Z", "events": [{"id": "b2", "type": "player-purchased-item", "actor": {"state": {"name": "zekken", "teamId": "SEN", "side": "defender"}}, "target": {"state": {"name": "Operator"}}}]},
        {"id": "e5", "seriesId": "synthetic_verify", "occurredAt": "2026-12-01T18:00:25.000Z", "events": [{"id": "ab1", "type": "player-used-ability", "actor": {"id": "p1", "state": {"name": "tenz_ctrl", "teamId": "SEN", "side": "attacker", "agent": "Omen", "game": {"position": {"x": -2490, "y": 2610}}}}, "target": {"id": "dark-cover", "state": {"name": "Dark Cover"}}}]},
        {"id": "e6", "seriesId": "synthetic_verify", "occurredAt": "2026-12-01T18:00:28.100Z", "events": [{"id": "k1", "type": "player-killed-player", "actor": {"state": {"name": "zekken", "teamId": "SEN"}}, "target": {"state": {"game": {"position": {"x": -3260, "y": -2890}}}}}]},
    ]
    supps = [
        {"grid_event_id": "ab1", "in_grid": True, "ability": "dark-cover", "quality": "ok", "interpolated": {"position": {"x": -2490.0, "y": 2610.0, "z": 120.0}, "view": {"x": -0.14, "y": -0.99, "z": 0.0}}},
    ]
    with tempfile.TemporaryDirectory() as tmpdir:
        ev_file = Path(tmpdir) / "events.jsonl"
        sp_file = Path(tmpdir) / "supp.jsonl"
        ev_file.write_text("\n".join(json.dumps(x) for x in envelopes), encoding="utf-8")
        sp_file.write_text("\n".join(json.dumps(x) for x in supps), encoding="utf-8")
        casts, inventories = adapter.parse_grid_jsonl_feed(ev_file, sp_file, default_map="Bind")

    inferred: List[InferredUtilityLanding] = infer_batch_utility_landings(casts)
    formatted_inv = {f"round_{r}_{player}": items for (r, player), items in inventories.items()}
    return {
        "series_id": "synthetic_verify",
        "parsed_cast_count": len(casts),
        "resolved_buy_inventories": formatted_inv,
        "inferred_landings": [item.model_dump() for item in inferred],
    }
