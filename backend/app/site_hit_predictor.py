from __future__ import annotations

from collections import Counter
from typing import Dict, List

from .data.vct_grid_dataset import MAP_EARLY_CUES, TEAMS_METADATA
from .map_geometry import get_map_topology
from .models import (
    RoundEconomyRecord,
    SiteHitPredictionRequest,
    SiteHitPredictionResponse,
)


def predict_site_hit_and_fake(
    req: SiteHitPredictionRequest,
    rounds: List[RoundEconomyRecord],
) -> SiteHitPredictionResponse:
    meta = TEAMS_METADATA.get(req.team_id, TEAMS_METADATA["SEN"])
    topo = get_map_topology(req.map_name)
    valid_sites = [s for s in topo.sites if s != "Mid"]

    # Empirical prior from historical rounds matching map (weighted slightly by buy tier)
    site_counts: Counter[str] = Counter({s: 2 for s in valid_sites})
    fake_flags: List[bool] = []
    rot_times: List[float] = []

    for r in rounds:
        w = 2 if r.buy_tier == req.buy_tier else 1
        if r.executed_site in valid_sites:
            site_counts[r.executed_site] += w
        fake_flags.append(r.was_fake)
        if r.defender_rotation_sec is not None:
            rot_times.append(r.defender_rotation_sec)

    raw_scores: Dict[str, float] = {s: float(site_counts[s]) for s in valid_sites}
    base_fake = (sum(1 for f in fake_flags if f) / max(1, len(fake_flags)))
    fake_prob = base_fake

    cues_catalog = {str(item["cue"]): item for item in MAP_EARLY_CUES[req.map_name]}
    notes: List[str] = []

    for cue_text in req.observed_cues:
        cue_obj = cues_catalog.get(cue_text)
        if not cue_obj:
            continue
        target_site = str(cue_obj["target_site"])
        weight = float(cue_obj["weight"])  # type: ignore[arg-type]
        fake_delta = float(cue_obj["fake_delta"])  # type: ignore[arg-type]

        if target_site in raw_scores:
            raw_scores[target_site] *= (1.0 + weight * 2.6)
        fake_prob = max(0.05, min(0.88, fake_prob + fake_delta))

        if fake_delta >= 0.20:
            notes.append(f"FAKE TELL DETECTED: '{cue_text}' boosts opposite-site hit ({target_site}) & raises Fake Alert by +{int(fake_delta * 100)}%.")
        else:
            notes.append(f"COMMIT TELL: '{cue_text}' reinforces {target_site}-Site execution (+{int(weight * 100)}% commit weight).")

    total_score = sum(raw_scores.values()) or 1.0
    site_probs = {s: round(raw_scores[s] / total_score, 2) for s in valid_sites}
    top_site = max(site_probs.items(), key=lambda kv: kv[1])[0]
    drift = round(1.0 - sum(site_probs.values()), 2)
    site_probs[top_site] = round(site_probs[top_site] + drift, 2)

    fake_prob = round(max(0.06, min(0.89, fake_prob)), 2)
    avg_rot = round(sum(rot_times) / max(1, len(rot_times)), 1) if rot_times else 9.6
    expected_exec_sec = (
        18.5 if req.team_id == "PRX" else (54.0 if req.team_id == "FNC" else 34.0)
    )
    if req.buy_tier in ("eco", "force"):
        expected_exec_sec = max(14.0, expected_exec_sec - 9.0)

    if fake_prob >= 0.42:
        rotation_call = (
            f"HOLD ANCHORS ({int(fake_prob * 100)}% Fake Probability): {meta['team_name']} is conditioning early utility — "
            f"keep 1 anchor locked on {top_site}-Site until Spike carrier is spotted! Expect real hit around {expected_exec_sec:.0f}s."
        )
    else:
        rotation_call = (
            f"EARLY ROTATE TO {top_site}-SITE ({int(site_probs[top_site] * 100)}% Hit Probability, Low {int(fake_prob * 100)}% Fake Risk): "
            f"Pre-stack 3 defenders toward {top_site} before {expected_exec_sec:.0f}s; opponent rotates in {avg_rot:.1f}s."
        )

    if not notes:
        notes.append(
            f"Pre-round baseline ({req.buy_tier} buy): {meta['team_name']} favors {top_site}-Site ({int(site_probs[top_site] * 100)}%) with {int(fake_prob * 100)}% baseline fake rate."
        )

    return SiteHitPredictionResponse(
        team_id=req.team_id,
        team_name=meta["team_name"],
        map_name=req.map_name,
        site_probabilities=site_probs,
        most_likely_site=top_site,
        fake_probability=fake_prob,
        expected_exec_time_sec=expected_exec_sec,
        expected_defender_rotation_sec=avg_rot,
        coach_rotation_call=rotation_call,
        cue_impact_notes=notes,
    )
