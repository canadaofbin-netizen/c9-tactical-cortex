from __future__ import annotations

from typing import List

from .data.vct_grid_dataset import TEAM_TENDENCIES
from .models import (
    CoachTimeoutCard,
    MapName,
    OperatorTriggerProfile,
    SiteHitPredictionResponse,
    TendencyComparisonResponse,
    TendencyDeltaItem,
    UtilityHotspotSummary,
)


def generate_5s_coach_timeout_cards(
    map_name: MapName,
    op_profile: OperatorTriggerProfile,
    hotspots: List[UtilityHotspotSummary],
    site_pred: SiteHitPredictionResponse,
    sample_rounds: int,
) -> List[CoachTimeoutCard]:
    """
    Implements the Dec 8 Cloud9 'Think Like a Coach' rule:
    Every card answers in <= 5 seconds with zero technical jargon:
      1) What pattern they run
      2) Exact trigger condition
      3) Immediate Cloud9 counter-decision
    """
    top_lane = op_profile.top_hold_lanes[0]
    cards: List[CoachTimeoutCard] = [
        CoachTimeoutCard(
            id="card_op_trigger",
            category="OPERATOR ALERT",
            urgency="CRITICAL" if op_profile.rich_rifle_op_rate >= 65.0 else "HIGH",
            headline_5s=op_profile.coach_5s_callout,
            trigger_when=f"Round 4+ Gun Rounds when {op_profile.primary_operator_player} bank >= {op_profile.bank_threshold_credits} creds",
            c9_counter_action=f"Drop early smoke on {top_lane.counter_smoke} + flash {top_lane.counter_flash} before {op_profile.avg_first_contact_sec:.0f}s.",
            evidence_stat=f"{op_profile.rich_rifle_op_rate:.0f}% Op Buy Rate • {top_lane.share_pct:.0f}% on {top_lane.site}",
            sample_size=sample_rounds,
        )
    ]

    if hotspots:
        top_util = hotspots[0]
        cards.append(
            CoachTimeoutCard(
                id="card_util_habit",
                category="UTILITY HABIT",
                urgency="HIGH",
                headline_5s=(
                    f"{map_name} {top_util.callout_name}: Opponent {top_util.top_agent} lands {top_util.top_ability} here "
                    f"in {top_util.share_pct:.0f}% of tracked setups ({int(top_util.mean_confidence * 100)}% zone lock) — "
                    f"wait 2.5s or counter-flash through before dry-swinging."
                ),
                trigger_when=f"{top_util.side} opening 20s execute / choke contest around {top_util.callout_name}",
                c9_counter_action=(
                    f"Position off-angle outside {top_util.callout_name} radius or trade immediately after {top_util.top_ability} fades."
                ),
                evidence_stat=f"{top_util.cast_count} Inferred Casts • {int(top_util.mean_confidence * 100)}% Spatial Confidence",
                sample_size=sum(h.cast_count for h in hotspots),
            )
        )

    fake_pct = int(site_pred.fake_probability * 100)
    top_site = site_pred.most_likely_site
    top_site_pct = int(site_pred.site_probabilities.get(top_site, 0.5) * 100)
    cards.append(
        CoachTimeoutCard(
            id="card_exec_fake",
            category="EXEC / FAKE TELL",
            urgency="CRITICAL" if fake_pct >= 38 else "TACTICAL",
            headline_5s=(
                f"{map_name} Rotation Rule: Opponent hits {top_site}-Site {top_site_pct}% on rifle rounds "
                f"with {fake_pct}% fake-utility conditioning — "
                + (
                    f"keep {top_site} anchor glued until Spike is seen!"
                    if fake_pct >= 35
                    else f"fast-rotate 3rd defender to {top_site} on double-utility cue."
                )
            ),
            trigger_when=f"Single early smoke without 2nd initiator cue (avg commit @ {site_pred.expected_exec_time_sec:.0f}s)",
            c9_counter_action=site_pred.coach_rotation_call,
            evidence_stat=f"{top_site_pct}% {top_site}-Site Bias • {fake_pct}% Fake Rate",
            sample_size=sample_rounds,
        )
    )

    cards.append(
        CoachTimeoutCard(
            id="card_outlaw_trap",
            category="ANTI-ECO TRAP",
            urgency="CRITICAL" if op_profile.round3_outlaw_rate >= 60.0 else "TACTICAL",
            headline_5s=(
                f"{map_name} Round 2/3 & Bonus: {op_profile.primary_operator_player} buys Outlaw {op_profile.round3_outlaw_rate:.0f}% "
                f"when bank is 2900-4300 — ban Light-Shield long peeks at {top_lane.counter_flash}!"
            ),
            trigger_when="Round 2/3 or post-loss bonus when sniper bank sits between 2900 and 4300 creds",
            c9_counter_action=f"Upgrade to Heavy Shields or crunch close-range site entry avoiding {top_lane.site} long lane.",
            evidence_stat=f"{op_profile.round3_outlaw_rate:.0f}% Mid-Econ Outlaw Rate",
            sample_size=sample_rounds,
        )
    )

    return cards


def compare_team_tendencies(
    primary_team_id: str,
    reference_team_id: str,
    map_name: MapName,
) -> TendencyComparisonResponse:
    primary = TEAM_TENDENCIES.get(primary_team_id, TEAM_TENDENCIES["SEN"])
    reference = TEAM_TENDENCIES.get(reference_team_id, TEAM_TENDENCIES["C9"])

    axes = [
        ("Early Choke Aggression (0-15s)", primary.early_aggression, reference.early_aggression),
        ("Operator Sightline Dependency", primary.operator_dependency, reference.operator_dependency),
        ("Utility-to-Entry Sync", primary.utility_exec_sync, reference.utility_exec_sync),
        ("Fake Utility Conditioning", primary.fake_conditioning_rate, reference.fake_conditioning_rate),
        ("Post-Plant / Retake Discipline", primary.retake_discipline, reference.retake_discipline),
        ("Round-3 / Bonus Outlaw Trap", primary.anti_eco_outlaw_usage, reference.anti_eco_outlaw_usage),
    ]

    deltas: List[TendencyDeltaItem] = []
    gaps: List[str] = []

    for label, p_val, r_val in axes:
        diff = round(p_val - r_val, 1)
        if abs(diff) < 7.0:
            note = f"Even matchup ({p_val:.0f} vs {r_val:.0f}) — trade on fundamental spacing."
        elif diff > 0:
            note = f"{primary.team_id} leans +{diff:.0f} pts heavier on {label.lower()} than {reference.team_id}."
        else:
            note = f"{reference.team_id} holds a +{abs(diff):.0f} pt edge in {label.lower()} over {primary.team_id}."

        deltas.append(
            TendencyDeltaItem(
                metric_label=label,
                primary_value=p_val,
                reference_value=r_val,
                delta=diff,
                coach_takeaway=note,
            )
        )

    if primary.operator_dependency - reference.operator_dependency >= 12.0:
        gaps.append(
            f"Punish {primary.team_id}'s heavy Operator reliance ({primary.operator_dependency:.0f}/100): drain their 4700-cred economy with coordinated smokes + jump-spot info, forcing awkward retakes."
        )
    if primary.early_aggression >= 80.0:
        gaps.append(
            f"Trap {primary.team_id}'s 0-12s W-aggression ({primary.early_aggression:.0f}/100) on {map_name}: hold passive crossfires behind first choke and let them dash into Cypher/KJ trips."
        )
    if primary.fake_conditioning_rate >= 50.0:
        gaps.append(
            f"Neutralize {primary.team_id}'s fake game ({primary.fake_conditioning_rate:.0f}/100): ban early rotations until Spike or 3+ footsteps confirm commit."
        )
    if primary.retake_discipline < reference.retake_discipline - 10.0:
        gaps.append(
            f"Exploit {primary.team_id}'s weaker retake discipline ({primary.retake_discipline:.0f} vs {reference.team_id} {reference.retake_discipline:.0f}): fast-hit site and play post-plant molly/spam lineups."
        )
    if not gaps:
        gaps.append(
            f"Attack {primary.team_id}'s weak-side sentinel anchor on {map_name} after baiting their primary initiator recon."
        )

    biggest = max(deltas, key=lambda d: abs(d.delta))
    gameplan_5s = (
        f"{primary.team_id} vs {reference.team_id} on {map_name}: Biggest swing is {biggest.metric_label} "
        f"({primary.team_id} {biggest.primary_value:.0f} vs {reference.team_id} {biggest.reference_value:.0f}) — {gaps[0]}"
    )

    return TendencyComparisonResponse(
        map_name=map_name,
        primary_team=primary,
        reference_team=reference,
        deltas=deltas,
        matchup_gameplan_5s=gameplan_5s,
        exploitable_gaps=gaps,
    )
