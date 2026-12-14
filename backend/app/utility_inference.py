from __future__ import annotations

import math
from collections import defaultdict
from typing import Dict, List, Tuple

from .map_geometry import angular_diff_deg, bearing_deg, euclidean_dist, get_map_topology
from .models import (
    AbilityCategory,
    CandidateLandingZone,
    GridAbilityCastEvent,
    InferredUtilityLanding,
    MapCalloutZone,
    MapName,
    Point2D,
    UtilityHotspotSummary,
)

# (min_range, optimal_range, max_range, gaussian_sigma) in normalized 0..100 map units
ABILITY_PHYSICS_PRIORS: Dict[AbilityCategory, Tuple[float, float, float, float]] = {
    "smoke": (8.0, 36.0, 74.0, 19.0),
    "flash": (3.0, 15.0, 34.0, 9.5),
    "recon": (7.0, 29.0, 60.0, 14.5),
    "molly": (4.0, 20.0, 44.0, 11.0),
    "trap": (0.0, 6.0, 18.0, 5.5),
    "barrier": (0.0, 5.0, 14.0, 4.5),
}

CATEGORY_AFFORDANCE_TAGS: Dict[AbilityCategory, Tuple[str, ...]] = {
    "smoke": ("smoke_choke",),
    "flash": ("flash_clear", "op_sightline"),
    "recon": ("recon_backwall", "recon_lane", "plant_default"),
    "molly": ("molly_corner", "plant_default"),
    "trap": ("trap_setup", "molly_corner"),
    "barrier": ("smoke_choke", "trap_setup"),
}


def _physics_range_score(dist: float, category: AbilityCategory) -> float:
    min_r, opt_r, max_r, sigma = ABILITY_PHYSICS_PRIORS[category]
    if dist > max_r:
        overflow = dist - max_r
        return max(0.015, 0.12 * math.exp(-(overflow * overflow) / 50.0))
    if dist < min_r:
        under = min_r - dist
        return max(0.18, math.exp(-(under * under) / 36.0))
    diff = dist - opt_r
    return max(0.15, math.exp(-(diff * diff) / (2.0 * sigma * sigma)))


def _heading_score(cast: GridAbilityCastEvent, zone: MapCalloutZone) -> float:
    zone_bearing = bearing_deg(cast.cast_origin, zone.center)
    if cast.aim_direction_deg is not None:
        diff = angular_diff_deg(cast.aim_direction_deg, zone_bearing)
        return max(0.05, math.exp(-(diff * diff) / (2.0 * 25.0 * 25.0)))

    # Without supplement aim vector, use tactical side progress heuristic:
    # Attackers spawn South (high Y) and project utility North (lower Y); Defenders project South or cross-site.
    dy = zone.center.y - cast.cast_origin.y
    if cast.side == "Attack":
        return 1.25 if dy <= 4.0 else 0.42
    return 1.22 if dy >= -6.0 else 0.55


def _affordance_score(cast: GridAbilityCastEvent, zone: MapCalloutZone) -> float:
    if "atk_staging" in zone.tactical_tags:
        return 0.18
    preferred_tags = CATEGORY_AFFORDANCE_TAGS[cast.ability_category]
    matched = sum(1 for t in preferred_tags if t in zone.tactical_tags)
    base = 1.0 + (1.45 * matched)

    # Side-specific tactical nuance: Attack smokes target deep site chokes/heaven; Defense smokes target entry chokes
    if cast.ability_category == "smoke":
        if cast.side == "Attack" and zone.zone_type in ("elevation", "choke") and zone.center.y <= 38.0:
            base *= 1.35
        elif cast.side == "Defense" and zone.zone_type == "choke" and zone.center.y >= 34.0:
            base *= 1.40
    elif cast.ability_category == "recon" and zone.zone_type in ("site", "lane"):
        base *= 1.25
    return round(base, 4)


def _engagement_score(cast: GridAbilityCastEvent, zone: MapCalloutZone) -> float:
    if not cast.subsequent_engagements:
        return 1.0
    boost = 1.0
    for cue in cast.subsequent_engagements:
        dist = euclidean_dist(cue.location, zone.center)
        time_decay = math.exp(-cue.delta_sec / 4.5)
        type_mult = 2.6 if cue.event_type == "flash_assist" else (2.1 if cue.event_type == "kill" else 1.7)
        spatial_match = math.exp(-(dist * dist) / (2.0 * 11.0 * 11.0))
        boost += type_mult * time_decay * spatial_match
    return round(boost, 4)


def infer_utility_landing(cast: GridAbilityCastEvent) -> InferredUtilityLanding:
    """
    Infers the landing zone, spatial confidence bands (68% / 90%), and directional cone
    for a GRID `player-used-ability` cast event without exact landing telemetry.
    """
    topo = get_map_topology(cast.map_name)
    raw_candidates: List[Tuple[MapCalloutZone, float, float, float, float]] = []

    for zone in topo.callouts:
        dist = euclidean_dist(cast.cast_origin, zone.center)
        p_phys = _physics_range_score(dist, cast.ability_category)
        p_head = _heading_score(cast, zone)
        p_aff = _affordance_score(cast, zone)
        p_eng = _engagement_score(cast, zone)
        unnorm = p_phys * p_head * p_aff * p_eng
        raw_candidates.append((zone, unnorm, p_phys, p_aff, p_eng))

    total_mass = sum(item[1] for item in raw_candidates) or 1e-9
    ranked = sorted(raw_candidates, key=lambda item: item[1], reverse=True)

    top_candidates: List[CandidateLandingZone] = []
    for zone, mass, p_phys, p_aff, p_eng in ranked[:4]:
        top_candidates.append(
            CandidateLandingZone(
                callout_id=zone.id,
                callout_name=zone.name,
                center=zone.center,
                probability=round(mass / total_mass, 4),
                physics_score=round(p_phys, 3),
                affordance_score=round(p_aff, 3),
                engagement_score=round(p_eng, 3),
            )
        )

    winner = top_candidates[0]
    top3 = top_candidates[:3]
    top3_mass = sum(c.probability for c in top3) or 1.0

    # Blend winner callout centroid with top-3 posterior mean (and slight pull toward 6s engagement if close)
    blend_x = 0.72 * winner.center.x + 0.28 * (sum(c.center.x * c.probability for c in top3) / top3_mass)
    blend_y = 0.72 * winner.center.y + 0.28 * (sum(c.center.y * c.probability for c in top3) / top3_mass)

    if cast.subsequent_engagements:
        nearest_cue = min(
            cast.subsequent_engagements,
            key=lambda cue: euclidean_dist(cue.location, winner.center),
        )
        if euclidean_dist(nearest_cue.location, winner.center) <= 14.0:
            blend_x = 0.80 * blend_x + 0.20 * nearest_cue.location.x
            blend_y = 0.80 * blend_y + 0.20 * nearest_cue.location.y

    inferred_pt = Point2D(
        x=round(max(2.0, min(98.0, blend_x)), 2),
        y=round(max(2.0, min(98.0, blend_y)), 2),
    )

    # Calibrate spatial confidence from posterior concentration + aim supplement + 6s engagement verification
    entropy = -sum(c.probability * math.log(max(c.probability, 1e-6)) for c in top_candidates)
    concentration = max(0.0, min(1.0, 1.0 - (entropy / 1.45)))
    aim_bonus = 0.10 if cast.aim_direction_deg is not None else 0.0
    eng_bonus = 0.12 if cast.subsequent_engagements else 0.0
    confidence = round(max(0.38, min(0.96, 0.42 + 0.36 * concentration + aim_bonus + eng_bonus)), 2)

    if confidence >= 0.76:
        tier = "HIGH"
    elif confidence >= 0.58:
        tier = "MEDIUM"
    else:
        tier = "EXPLORATORY"

    # Uncertainty bands shrink as posterior confidence increases
    uncertainty_scale = 1.32 - (0.72 * confidence)
    r68 = round(max(3.8, 8.8 * uncertainty_scale), 2)
    r90 = round(max(6.4, 14.2 * uncertainty_scale), 2)

    cone_angle = round(bearing_deg(cast.cast_origin, inferred_pt), 1)
    cone_len = round(max(4.0, euclidean_dist(cast.cast_origin, inferred_pt)), 2)
    cone_spread = round(max(14.0, 42.0 * uncertainty_scale), 1)

    cues_used = len(cast.subsequent_engagements) > 0
    rationale_parts = [
        f"{cast.agent} {cast.ability_name} ({cast.ability_category}) cast from ({cast.cast_origin.x:.0f}, {cast.cast_origin.y:.0f})",
        f"matches {winner.callout_name} range/choke geometry ({int(winner.probability * 100)}% posterior)",
    ]
    if cast.aim_direction_deg is not None:
        rationale_parts.append(f"aligned with GRID aim vector {cast.aim_direction_deg:.0f}°")
    if cues_used:
        first_cue = cast.subsequent_engagements[0]
        rationale_parts.append(
            f"confirmed by {first_cue.event_type.replace('_', ' ')} +{first_cue.delta_sec:.1f}s post-cast"
        )

    return InferredUtilityLanding(
        event_id=cast.event_id,
        round_number=cast.round_number,
        timestamp_sec=cast.timestamp_sec,
        team_id=cast.team_id,
        player_name=cast.player_name,
        agent=cast.agent,
        side=cast.side,
        ability_id=cast.ability_id,
        ability_name=cast.ability_name,
        ability_category=cast.ability_category,
        cast_origin=cast.cast_origin,
        inferred_center=inferred_pt,
        primary_callout=winner.callout_name,
        confidence=confidence,
        confidence_tier=tier,  # type: ignore[arg-type]
        radius_68=r68,
        radius_90=r90,
        cone_angle_deg=cone_angle,
        cone_spread_deg=cone_spread,
        cone_length=cone_len,
        used_engagement_update=cues_used,
        candidates=top_candidates,
        inference_rationale="; ".join(rationale_parts) + ".",
    )


def infer_batch_utility_landings(casts: List[GridAbilityCastEvent]) -> List[InferredUtilityLanding]:
    return [infer_utility_landing(c) for c in casts]


def summarize_utility_hotspots(
    inferred_events: List[InferredUtilityLanding],
    map_name: MapName,
) -> List[UtilityHotspotSummary]:
    if not inferred_events:
        return []
    topo = get_map_topology(map_name)
    callout_centers = {c.name: c.center for c in topo.callouts}

    grouped: Dict[Tuple[str, AbilityCategory, Side], List[InferredUtilityLanding]] = defaultdict(list)
    for ev in inferred_events:
        grouped[(ev.primary_callout, ev.ability_category, ev.side)].append(ev)

    total = len(inferred_events)
    summaries: List[UtilityHotspotSummary] = []
    for (callout, cat, side), items in grouped.items():
        count = len(items)
        mean_conf = sum(i.confidence for i in items) / count
        top_item = max(items, key=lambda i: i.confidence)
        avg_orig_x = sum(i.cast_origin.x for i in items) / count
        avg_orig_y = sum(i.cast_origin.y for i in items) / count
        target_pt = callout_centers.get(callout, top_item.inferred_center)

        action_verb = {
            "smoke": "blocks sightline at",
            "flash": "pop-flashes through",
            "recon": "clears corners at",
            "molly": "denies plant/cubby at",
            "trap": "anchors flank at",
            "barrier": "walls off",
        }[cat]
        coach_note = (
            f"{side}: {top_item.agent} ({top_item.ability_name}) {action_verb} {callout} "
            f"around {sum(i.timestamp_sec for i in items) / count:.0f}s ({int(round(mean_conf * 100))}% zone confidence)."
        )

        summaries.append(
            UtilityHotspotSummary(
                callout_name=callout,
                ability_category=cat,
                top_agent=top_item.agent,
                top_ability=top_item.ability_name,
                side=side,
                cast_count=count,
                share_pct=round((count / total) * 100.0, 1),
                mean_confidence=round(mean_conf, 2),
                sample_origin=Point2D(x=round(avg_orig_x, 2), y=round(avg_orig_y, 2)),
                target_center=target_pt,
                coach_note=coach_note,
            )
        )

    summaries.sort(key=lambda s: (s.cast_count, s.mean_confidence), reverse=True)
    return summaries[:8]
