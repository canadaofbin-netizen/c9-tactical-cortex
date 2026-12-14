from __future__ import annotations

from collections import Counter
from typing import Dict, List

from .data.vct_grid_dataset import TEAMS_METADATA
from .map_geometry import get_map_topology
from .models import (
    EconomyBuyPredictionRequest,
    EconomyBuyPredictionResponse,
    HoldLaneStat,
    MapName,
    OperatorTriggerProfile,
    RoundEconomyRecord,
)


def _agent_escape_mechanic(agent: str) -> str:
    low = agent.strip().lower()
    mapping = {
        "jett": "Jett Tailwind dash",
        "yoru": "Yoru Gatecrash TP",
        "chamber": "Chamber Rendezvous TP",
        "neon": "Neon High Gear slide",
        "waylay": "Waylay Refract recall",
        "raze": "Raze Blast Pack satchel",
        "reyna": "Reyna Dismiss",
    }
    return mapping.get(low, f"{agent} reposition ability")


def build_operator_trigger_profile(
    team_id: str,
    map_name: MapName,
    rounds: List[RoundEconomyRecord],
) -> OperatorTriggerProfile:
    meta = TEAMS_METADATA.get(team_id, TEAMS_METADATA["SEN"])
    topo = get_map_topology(map_name)

    def_rounds = [r for r in rounds if r.side == "Defense"]
    def_gun_rounds = [r for r in def_rounds if r.round_number not in (1, 2, 13, 14) and r.team_avg_bank >= 3600]
    rich_def_rounds = [r for r in def_rounds if r.round_number not in (1, 2, 3, 13, 14, 15) and r.player_bank >= 4700]
    mid_econ_rounds = [r for r in rounds if r.round_number in (2, 3, 14, 15) or (2400 <= r.player_bank <= 4350)]

    sniper_rounds = [r for r in def_rounds if r.weapon_purchased in ("Operator", "Outlaw", "Marshal")]
    rich_op_rounds = [r for r in rich_def_rounds if r.weapon_purchased == "Operator"]
    outlaw_rounds = [r for r in mid_econ_rounds if r.weapon_purchased == "Outlaw"]

    overall_sniper_rate = round((len(sniper_rounds) / max(1, len(def_rounds))) * 100.0, 1)
    rich_op_rate = round((len(rich_op_rounds) / max(1, len(rich_def_rounds))) * 100.0, 1)
    outlaw_rate = round((len(outlaw_rounds) / max(1, len(mid_econ_rounds))) * 100.0, 1)

    lane_counts: Counter[str] = Counter()
    lane_wins: Counter[str] = Counter()
    contact_times: List[float] = []

    for r in sniper_rounds or def_gun_rounds:
        if r.opening_hold_lane:
            lane_counts[r.opening_hold_lane] += 1
            if r.round_won:
                lane_wins[r.opening_hold_lane] += 1
        if r.first_contact_sec is not None:
            contact_times.append(r.first_contact_sec)

    total_holds = sum(lane_counts.values()) or 1
    lane_stats: List[HoldLaneStat] = []
    for lane in topo.op_lanes:
        cnt = lane_counts.get(lane.name, 0)
        wins = lane_wins.get(lane.name, 0)
        lane_stats.append(
            HoldLaneStat(
                lane_id=lane.id,
                lane_name=lane.name,
                site=lane.site,
                hold_count=cnt,
                share_pct=round((cnt / total_holds) * 100.0, 1),
                opening_kill_rate=round((wins / max(1, cnt)) * 100.0, 1) if cnt > 0 else 45.0,
                holder_origin=lane.holder_origin,
                watch_target=lane.watch_target,
                counter_smoke=lane.counter_smoke_callout,
                counter_flash=lane.counter_flash_callout,
            )
        )
    lane_stats.sort(key=lambda l: l.share_pct, reverse=True)
    top_lane = lane_stats[0]
    avg_contact = round(sum(contact_times) / max(1, len(contact_times)), 1) if contact_times else 9.5

    op_player = rounds[0].primary_op_player if rounds else meta["op_player"]
    op_agent = rounds[0].primary_op_agent if rounds else meta["op_agent"]
    escape_phrase = _agent_escape_mechanic(op_agent)

    if rich_op_rate >= 65.0:
        callout_5s = (
            f"{map_name} {top_lane.site}-Site ({top_lane.lane_name.split('->')[0].strip()}): "
            f"{op_player} ({op_agent}) buys Operator on {rich_op_rate:.0f}% of Round 4+ gun rounds when bank >= 4700 — "
            f"smoke {top_lane.counter_smoke} early & jump-spot/flash {top_lane.counter_flash} before {avg_contact:.0f}s."
        )
    elif outlaw_rate >= 55.0:
        callout_5s = (
            f"{map_name} Anti-Eco Alert: {op_player} ({op_agent}) forces Outlaw (2400 creds) on {outlaw_rate:.0f}% of Round 2/3 & bonus rounds "
            f"(bank 2400-4300) at {top_lane.counter_flash} — avoid light-shield dry peeks; double-swing after flash."
        )
    else:
        callout_5s = (
            f"{map_name} Rifle Discipline: {op_player} ({op_agent}) buys Operator selectively ({rich_op_rate:.0f}% when bank >= 4700), "
            f"favoring {top_lane.lane_name.split('->')[0].strip()} — clear {top_lane.counter_flash} with recon before committing."
        )

    protocol = [
        f"Pre-smoke {top_lane.counter_smoke} before {max(5.0, avg_contact - 2.0):.0f}s round clock to break {op_player}'s opening sightline.",
        f"Pop-flash or drone {top_lane.counter_flash} to force {escape_phrase} cooldown before entry.",
        f"If C9 is on Light Shields vs 2400-4300 bank ({outlaw_rate:.0f}% Outlaw risk), avoid long 1v1 lanes at {top_lane.site}.",
    ]

    return OperatorTriggerProfile(
        team_id=team_id,
        team_name=meta["team_name"],
        map_name=map_name,
        primary_operator_player=op_player,
        primary_agent=op_agent,
        total_defense_gun_rounds=len(def_gun_rounds),
        overall_sniper_rate=overall_sniper_rate,
        rich_rifle_op_rate=rich_op_rate,
        round3_outlaw_rate=outlaw_rate,
        bank_threshold_credits=4700,
        avg_first_contact_sec=avg_contact,
        top_hold_lanes=lane_stats,
        coach_5s_callout=callout_5s,
        counter_utility_protocol=protocol,
    )


def predict_round_economy_buy(
    req: EconomyBuyPredictionRequest,
    profile: OperatorTriggerProfile,
) -> EconomyBuyPredictionResponse:
    """
    Enforces exact VALORANT shop credit thresholds:
      - Pistol Rounds (R1 & R13): 800 start credits -> sidearm/utility only
      - Outlaw: 2,400 credits (0% if player_bank < 2,400 and team_avg_bank < 4,500)
      - Vandal / Phantom: 2,900 credits (0% if player_bank < 2,900 and team_avg_bank < 4,700)
      - Operator: 4,700 credits (0% if player_bank < 4,700)
    """
    is_pistol = req.round_number in (1, 13)
    p_bank = 800 if is_pistol else req.primary_player_bank
    t_bank = 800 if is_pistol else req.team_avg_bank
    top_lane = profile.top_hold_lanes[0]
    escape_phrase = _agent_escape_mechanic(profile.primary_agent)

    probs: Dict[str, float]
    if is_pistol or p_bank < 1600:
        probs = {
            "Operator": 0.0,
            "Outlaw": 0.0,
            "Vandal/Phantom": 0.0,
            "Bulldog/Spectre": 0.0 if is_pistol else 0.08,
            "Sheriff/Classic": 1.0 if is_pistol else 0.92,
        }
    elif p_bank < 2400:
        # Cannot afford Outlaw (2400), Vandal/Phantom (2900), or Operator (4700) without rich teammate hero-drop
        can_hero_outlaw = t_bank >= 4500
        can_hero_rifle = t_bank >= 4700
        force_boost = 0.20 if (req.post_timeout or req.loss_streak >= 2) else 0.0
        smg_prob = round(0.34 + force_boost, 2)
        outlaw_prob = 0.05 if can_hero_outlaw else 0.0
        rifle_prob = 0.08 if can_hero_rifle else 0.0
        eco_prob = round(max(0.05, 1.0 - smg_prob - outlaw_prob - rifle_prob), 2)
        probs = {
            "Operator": 0.0,
            "Outlaw": outlaw_prob,
            "Vandal/Phantom": rifle_prob,
            "Bulldog/Spectre": smg_prob,
            "Sheriff/Classic": eco_prob,
        }
    elif p_bank < 2900:
        # 2400 <= p_bank < 2900: Outlaw (2400), Bulldog (2050), Guardian (2250), Spectre (1600) affordable; Rifle (2900) requires hero-drop!
        outlaw_base = min(0.68, max(0.10, (profile.round3_outlaw_rate / 100.0) * 0.75))
        if req.round_number in (2, 3, 14, 15) or req.post_timeout:
            outlaw_prob = round(min(0.72, outlaw_base + 0.12), 2)
        else:
            outlaw_prob = round(outlaw_base, 2)
        rifle_prob = 0.10 if t_bank >= 4700 else 0.0
        smg_prob = round(max(0.18, 0.72 - outlaw_prob - rifle_prob), 2)
        eco_prob = round(max(0.05, 1.0 - outlaw_prob - rifle_prob - smg_prob), 2)
        probs = {
            "Operator": 0.0,
            "Outlaw": outlaw_prob,
            "Vandal/Phantom": rifle_prob,
            "Bulldog/Spectre": smg_prob,
            "Sheriff/Classic": eco_prob,
        }
    elif p_bank < 4700:
        # 2900 <= p_bank < 4700: Outlaw + Vandal/Phantom affordable; Operator (4700) strictly 0.0!
        outlaw_base = min(0.82, max(0.14, profile.round3_outlaw_rate / 100.0))
        if req.round_number in (2, 3, 14, 15):
            outlaw_prob = round(min(0.84, outlaw_base + 0.14), 2)
        elif t_bank < 3500:
            outlaw_prob = round(min(0.75, outlaw_base + 0.05), 2)
        else:
            outlaw_prob = round(max(0.10, outlaw_base * 0.42), 2)

        rifle_prob = round(max(0.12, min(0.82, (1.0 - outlaw_prob) * (0.85 if p_bank >= 3900 else 0.45))), 2)
        smg_prob = round(max(0.03, 0.96 - outlaw_prob - rifle_prob), 2)
        eco_prob = round(max(0.0, 1.0 - outlaw_prob - rifle_prob - smg_prob), 2)
        probs = {
            "Operator": 0.0,
            "Outlaw": outlaw_prob,
            "Vandal/Phantom": rifle_prob,
            "Bulldog/Spectre": smg_prob,
            "Sheriff/Classic": eco_prob,
        }
    else:
        # p_bank >= 4700: Operator (4,700 creds) unlocked!
        base_op = profile.rich_rifle_op_rate / 100.0
        if req.side == "Attack":
            base_op *= 0.38
        if req.post_timeout:
            base_op = min(0.90, base_op + 0.08)
        if t_bank < 3700:
            base_op *= 0.72
        op_prob = round(max(0.08, min(0.90, base_op)), 2)
        outlaw_prob = 0.05
        rifle_prob = round(max(0.04, 0.93 - op_prob), 2)
        probs = {
            "Operator": op_prob,
            "Outlaw": outlaw_prob,
            "Vandal/Phantom": rifle_prob,
            "Bulldog/Spectre": 0.02,
            "Sheriff/Classic": 0.0,
        }

    total = sum(probs.values()) or 1.0
    probs = {k: round(v / total, 2) for k, v in probs.items()}
    top_weapon = max(probs.items(), key=lambda kv: kv[1])[0]
    drift = round(1.0 - sum(probs.values()), 2)
    probs[top_weapon] = round(max(0.0, probs[top_weapon] + drift), 2)

    if probs["Operator"] >= 0.50:
        banner = "CRITICAL OPERATOR THREAT"
        callout = (
            f"TIMEOUT CALL: {profile.primary_operator_player} has {p_bank} creds -> {int(round(probs['Operator'] * 100))}% Operator probability "
            f"on {top_lane.lane_name}. Smoke {top_lane.counter_smoke} immediately & flash {top_lane.counter_flash} before peeking!"
        )
        steps = profile.counter_utility_protocol
    elif probs["Outlaw"] >= 0.42:
        banner = "OUTLAW ANTI-ECO TRAP"
        callout = (
            f"TIMEOUT CALL: {profile.primary_operator_player} at {p_bank} creds -> {int(round(probs['Outlaw'] * 100))}% Outlaw (2400c) trap risk "
            f"at {top_lane.counter_flash}. One body-shot kills Light Shields (140 dmg vs 125 HP) — buy Heavy Shields or crunch close-range!"
        )
        steps = [
            "Prioritize Heavy Shields (150 HP) over extra utility if bank permits; Outlaw 1-taps 125 HP Light Shields.",
            f"Path through tight close-quarters choke instead of long {top_lane.lane_name.split('->')[0].strip()} corridor.",
            f"Use {top_lane.counter_flash} flash to force {escape_phrase} off initial angle.",
        ]
    elif probs["Vandal/Phantom"] >= 0.45:
        banner = "STANDARD RIFLE SETUP"
        callout = (
            f"TIMEOUT CALL: Expect full Vandal/Phantom buy ({int(round(probs['Vandal/Phantom'] * 100))}%, Op {int(round(probs['Operator'] * 100))}%). "
            f"Work standard default control and contest {top_lane.counter_flash} with trade spacing."
        )
        steps = [
            f"Default 1-3-1 / 2-1-2 to bait defensive smokes at {top_lane.counter_smoke} before 45s.",
            "Save 1 flash + 1 molly for post-plant stall.",
        ]
    else:
        banner = "LOW-ECON FORCE / ECO"
        callout = (
            f"TIMEOUT CALL: Low opponent economy ({'Pistol 800c reset' if is_pistol else f'player {p_bank}c / team {t_bank}c'}) -> "
            f"{int(round((probs['Sheriff/Classic'] + probs['Bulldog/Spectre']) * 100))}% Sidearm/SMG stack risk. Clear close corners with drone — zero solo pushes!"
        )
        steps = [
            "Group 3-2 at long range where Vandal/Phantom out-duels Sheriffs/Stingers.",
            "Mandatory recon/drone clear on close rat corners (Lamps / Hookah / Tree / Garage) to deny free gun upgrades.",
        ]

    return EconomyBuyPredictionResponse(
        team_id=req.team_id,
        team_name=profile.team_name,
        map_name=req.map_name,
        primary_player=profile.primary_operator_player,
        primary_agent=profile.primary_agent,
        threat_banner=banner,  # type: ignore[arg-type]
        weapon_probabilities=probs,
        predicted_primary_weapon=top_weapon,
        predicted_hold_lane=top_lane.lane_name,
        predicted_hold_origin=top_lane.holder_origin,
        predicted_watch_target=top_lane.watch_target,
        coach_5s_callout=callout,
        counter_utility_steps=steps,
    )
