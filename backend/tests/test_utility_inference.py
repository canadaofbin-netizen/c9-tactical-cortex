from __future__ import annotations

from app.models import EngagementCue, GridAbilityCastEvent, Point2D
from app.utility_inference import infer_utility_landing, summarize_utility_hotspots
from app.grid_adapter import GRIDEsportsAdapter


def test_short_range_flash_respects_physics_envelope() -> None:
    # Flash cast from Bind B-Long (18, 58) must land on B-side choke (B Garden / B Long / B Hookah), never across map at A Showers (85, 36)!
    cast = GridAbilityCastEvent(
        event_id="test_flash_1",
        series_id="s1",
        map_name="Bind",
        round_number=5,
        timestamp_sec=9.0,
        team_id="PRX",
        team_name="Pacific Paper Rex-Style",
        player_name="d4v41",
        agent="Skye",
        side="Attack",
        ability_id="skye_guiding_light",
        ability_name="Guiding Light",
        ability_category="flash",
        cast_origin=Point2D(x=18.0, y=58.0),
        aim_direction_deg=None,
        subsequent_engagements=[],
    )
    res = infer_utility_landing(cast)
    assert res.primary_callout in ("B Garden Choke", "B Long", "B Hookah Window")
    assert "Showers" not in res.primary_callout
    assert res.radius_68 < res.radius_90


def test_engagement_within_6s_boosts_target_posterior_and_confidence() -> None:
    base_cast = GridAbilityCastEvent(
        event_id="test_smoke_base",
        series_id="s1",
        map_name="Ascent",
        round_number=7,
        timestamp_sec=15.0,
        team_id="SEN",
        team_name="Apex Sentinels",
        player_name="tenz_ctrl",
        agent="Omen",
        side="Attack",
        ability_id="omen_dark_cover",
        ability_name="Dark Cover",
        ability_category="smoke",
        cast_origin=Point2D(x=74.0, y=62.0),
        aim_direction_deg=None,
        subsequent_engagements=[],
    )
    without_cue = infer_utility_landing(base_cast)

    with_cue_cast = base_cast.model_copy(
        update={
            "event_id": "test_smoke_engaged",
            "subsequent_engagements": [
                EngagementCue(
                    delta_sec=2.4,
                    event_type="kill",
                    location=Point2D(x=63.5, y=35.5),  # Right at Ascent A Tree / Door
                    actor_team_id="SEN",
                )
            ],
        }
    )
    with_cue = infer_utility_landing(with_cue_cast)

    assert with_cue.used_engagement_update is True
    assert with_cue.primary_callout == "A Tree / Door"
    assert with_cue.confidence > without_cue.confidence
    assert with_cue.radius_68 <= without_cue.radius_68


def test_hotspot_aggregation_across_maps() -> None:
    adapter = GRIDEsportsAdapter()
    for map_name in ("Ascent", "Bind", "Haven", "Lotus"):
        casts = adapter.get_ability_casts("SEN", map_name)  # type: ignore[arg-type]
        inferred = [infer_utility_landing(c) for c in casts]
        hotspots = summarize_utility_hotspots(inferred, map_name)  # type: ignore[arg-type]
        assert len(hotspots) >= 4
        assert hotspots[0].cast_count >= hotspots[-1].cast_count
        assert 0.0 < hotspots[0].mean_confidence <= 1.0
