from __future__ import annotations

from typing import Dict, List, Tuple
from ..map_geometry import MAP_TOPOLOGIES, bearing_deg
from ..models import (
    AbilityCategory,
    EngagementCue,
    GridAbilityCastEvent,
    MapName,
    Point2D,
    RoundEconomyRecord,
    Side,
    TeamTendencyMetrics,
)

# Valid 5-player / 5-agent single-map rosters (1 player = 1 consistent agent per series)
TEAMS_METADATA: Dict[str, Dict[str, str]] = {
    "G2": {
        "team_id": "G2",
        "team_name": "G2 Esports (VCT Americas)",
        "region": "Americas",
        "archetype": "Heavy Sniper Pressure (JAWGEMO Op + Outlaw) & Layered Execs",
        "op_player": "JAWGEMO",
        "op_agent": "Yoru",
        "smoke_player": "valyn",
        "smoke_agent": "Omen",
        "init_player": "trent",
        "init_agent": "Sova",
        "flex_player": "JonahP",
        "flex_agent": "Kayo",
        "sent_player": "leaf",
        "sent_agent": "Vyse",
    },
    "SEN": {
        "team_id": "SEN",
        "team_name": "Sentinels (VCT Americas)",
        "region": "Americas",
        "archetype": "Structured Choke Control & zekken/N4RRATE Early Sightline Picks",
        "op_player": "zekken",
        "op_agent": "Jett",
        "smoke_player": "bang",
        "smoke_agent": "Omen",
        "init_player": "N4RRATE",
        "init_agent": "Fade",
        "flex_player": "Zellsis",
        "flex_agent": "Kayo",
        "sent_player": "johnqt",
        "sent_agent": "Viper",
    },
    "NRG": {
        "team_id": "NRG",
        "team_name": "NRG Esports (VCT Americas)",
        "region": "Americas",
        "archetype": "High-Volume Defense Operator (mada) & Odin Wallbang Setups",
        "op_player": "mada",
        "op_agent": "Jett",
        "smoke_player": "s0m",
        "smoke_agent": "Omen",
        "init_player": "brawk",
        "init_agent": "Sova",
        "flex_player": "Ethan",
        "flex_agent": "Skye",
        "sent_player": "FNS",
        "sent_agent": "Viper",
    },
    "PRX": {
        "team_id": "PRX",
        "team_name": "Pacific Paper Rex-Style (W-Aggro)",
        "region": "Pacific",
        "archetype": "Hyper-Aggressive Early Flash Pop & Round-3 Outlaw Traps",
        "op_player": "something",
        "op_agent": "Jett",
        "smoke_player": "mindfreak",
        "smoke_agent": "Omen",
        "init_player": "Sova_PRX",
        "init_agent": "Fade",
        "flex_player": "d4v41",
        "flex_agent": "Skye",
        "sent_player": "f0rsakeN",
        "sent_agent": "Killjoy",
    },
    "FNC": {
        "team_id": "FNC",
        "team_name": "EMEA Fnatic-Style (Default & Fake)",
        "region": "EMEA",
        "archetype": "Slow Map-Control Defaults & High-Rate Fake Conditioning",
        "op_player": "Derke",
        "op_agent": "Jett",
        "smoke_player": "Boaster",
        "smoke_agent": "Omen",
        "init_player": "Leo",
        "init_agent": "Sova",
        "flex_player": "Chronicle",
        "flex_agent": "Kayo",
        "sent_player": "Alfajer",
        "sent_agent": "Killjoy",
    },
    "C9": {
        "team_id": "C9",
        "team_name": "Cloud9 (VCT Americas)",
        "region": "Americas",
        "archetype": "OXY Entry/Outlaw Tempo & Balanced Mid-Round Trade Discipline",
        "op_player": "OXY",
        "op_agent": "Jett",
        "smoke_player": "v1c",
        "smoke_agent": "Omen",
        "init_player": "Rossy",
        "init_agent": "Sova",
        "flex_player": "Xeppaa",
        "flex_agent": "Kayo",
        "sent_player": "mitch",
        "sent_agent": "Killjoy",
    },
    "C9_GC": {
        "team_id": "C9_GC",
        "team_name": "Cloud9 GC (Game Changers NA)",
        "region": "Game Changers NA",
        "archetype": "Fast Neon/Fade Execs & Disciplined Vyse/Viper Post-Plant Stall",
        "op_player": "marceline",
        "op_agent": "Neon",
        "smoke_player": "gia",
        "smoke_agent": "Omen",
        "init_player": "leelee",
        "init_agent": "Fade",
        "flex_player": "yunie",
        "flex_agent": "Vyse",
        "sent_player": "sarie",
        "sent_agent": "Viper",
    },
}

AGENT_SIGNATURE_ABILITIES: Dict[Tuple[str, AbilityCategory], Tuple[str, str]] = {
    ("Omen", "smoke"): ("omen_dark_cover", "Dark Cover"),
    ("Sova", "recon"): ("sova_recon_bolt", "Recon Bolt"),
    ("Fade", "recon"): ("fade_haunt", "Haunt"),
    ("Kayo", "flash"): ("kayo_flash_drive", "FLASH/drive"),
    ("Skye", "flash"): ("skye_guiding_light", "Guiding Light"),
    ("Vyse", "flash"): ("vyse_arc_rose", "Arc Rose"),
    ("Vyse", "molly"): ("vyse_razorvine", "Razorvine"),
    ("Vyse", "barrier"): ("vyse_shear", "Shear"),
    ("Viper", "molly"): ("viper_snake_bite", "Snake Bite"),
    ("Killjoy", "molly"): ("kj_nanoswarm", "Nanoswarm"),
    ("Killjoy", "trap"): ("kj_alarmbot", "Alarmbot"),
}


def _resolve_consistent_caster(meta: Dict[str, str], cat: AbilityCategory) -> Tuple[str, str, str, str]:
    """Maps ability category to the team's fixed 5-player roster so 1 player never switches agents mid-series."""
    if cat == "smoke":
        p, ag = meta["smoke_player"], meta["smoke_agent"]
    elif cat == "recon":
        p, ag = meta["init_player"], meta["init_agent"]
    elif cat == "flash":
        p, ag = meta["flex_player"], meta["flex_agent"]
    else:
        p, ag = meta["sent_player"], meta["sent_agent"]

    ab_id, ab_name = AGENT_SIGNATURE_ABILITIES.get(
        (ag, cat),
        AGENT_SIGNATURE_ABILITIES.get((ag, "molly"), ("viper_snake_bite", "Snake Bite")),
    )
    return p, ag, ab_id, ab_name


TEAM_TENDENCIES: Dict[str, TeamTendencyMetrics] = {
    "G2": TeamTendencyMetrics(
        team_id="G2",
        team_name=TEAMS_METADATA["G2"]["team_name"],
        region="Americas",
        archetype=TEAMS_METADATA["G2"]["archetype"],
        early_aggression=76.0,
        operator_dependency=86.0,
        utility_exec_sync=92.0,
        fake_conditioning_rate=44.0,
        retake_discipline=88.0,
        anti_eco_outlaw_usage=74.0,
        signature_habit="JAWGEMO deploys high-frequency Operator + Round-3/Bonus Outlaw (2400c) across VCT Americas maps while trent/leaf layer Sova + Vyse stall utility.",
    ),
    "SEN": TeamTendencyMetrics(
        team_id="SEN",
        team_name=TEAMS_METADATA["SEN"]["team_name"],
        region="Americas",
        archetype=TEAMS_METADATA["SEN"]["archetype"],
        early_aggression=68.0,
        operator_dependency=82.0,
        utility_exec_sync=87.0,
        fake_conditioning_rate=29.0,
        retake_discipline=81.0,
        anti_eco_outlaw_usage=54.0,
        signature_habit="zekken & N4RRATE contest opening choke sightlines on Round 4+ when bank >= 4700 while johnqt/Zellsis anchor weak-side chokes.",
    ),
    "NRG": TeamTendencyMetrics(
        team_id="NRG",
        team_name=TEAMS_METADATA["NRG"]["team_name"],
        region="Americas",
        archetype=TEAMS_METADATA["NRG"]["archetype"],
        early_aggression=64.0,
        operator_dependency=85.0,
        utility_exec_sync=83.0,
        fake_conditioning_rate=38.0,
        retake_discipline=77.0,
        anti_eco_outlaw_usage=42.0,
        signature_habit="mada anchors Defense Operator heavily when bank >= 4700 paired with brawk Sova recon + Odin wallbang spam lanes.",
    ),
    "PRX": TeamTendencyMetrics(
        team_id="PRX",
        team_name=TEAMS_METADATA["PRX"]["team_name"],
        region="Pacific",
        archetype=TEAMS_METADATA["PRX"]["archetype"],
        early_aggression=93.0,
        operator_dependency=68.0,
        utility_exec_sync=89.0,
        fake_conditioning_rate=18.0,
        retake_discipline=61.0,
        anti_eco_outlaw_usage=82.0,
        signature_habit="Forces Round-3 / Bonus Outlaw (2400c) 76% of the time (bank 2400-4300) and double-flashes main chokes inside the first 11 seconds.",
    ),
    "FNC": TeamTendencyMetrics(
        team_id="FNC",
        team_name=TEAMS_METADATA["FNC"]["team_name"],
        region="EMEA",
        archetype=TEAMS_METADATA["FNC"]["archetype"],
        early_aggression=44.0,
        operator_dependency=61.0,
        utility_exec_sync=91.0,
        fake_conditioning_rate=64.0,
        retake_discipline=92.0,
        anti_eco_outlaw_usage=41.0,
        signature_habit="Throws single early smoke + recon on opposite site to pull 2 defenders (41% fake rate) before hitting primary site under 32s.",
    ),
    "C9": TeamTendencyMetrics(
        team_id="C9",
        team_name=TEAMS_METADATA["C9"]["team_name"],
        region="Americas",
        archetype=TEAMS_METADATA["C9"]["archetype"],
        early_aggression=78.0,
        operator_dependency=69.0,
        utility_exec_sync=85.0,
        fake_conditioning_rate=34.0,
        retake_discipline=82.0,
        anti_eco_outlaw_usage=71.0,
        signature_habit="OXY mixes aggressive Outlaw bonus rounds with Operator sightline holds while v1c & Xeppaa trade mid-round chokes.",
    ),
    "C9_GC": TeamTendencyMetrics(
        team_id="C9_GC",
        team_name=TEAMS_METADATA["C9_GC"]["team_name"],
        region="Game Changers NA",
        archetype=TEAMS_METADATA["C9_GC"]["archetype"],
        early_aggression=83.0,
        operator_dependency=58.0,
        utility_exec_sync=88.0,
        fake_conditioning_rate=37.0,
        retake_discipline=84.0,
        anti_eco_outlaw_usage=64.0,
        signature_habit="Fast Fade Haunt + Neon High Gear lane entries backed by Vyse Shear & Viper post-plant control across Lotus, Haven, and Ascent.",
    ),
}


MAP_EARLY_CUES: Dict[MapName, List[Dict[str, object]]] = {
    "Bind": [
        {"cue": "Omen Dark Cover cast from B Fountain (0-15s)", "target_site": "B", "weight": 0.34, "fake_delta": -0.06},
        {"cue": "Skye/Sova Recon towards B Back Hall", "target_site": "B", "weight": 0.29, "fake_delta": -0.10},
        {"cue": "Viper/Tejo Molly towards B Hookah Window", "target_site": "B", "weight": 0.26, "fake_delta": -0.08},
        {"cue": "Lone Smoke on A Heaven with zero Showers presence", "target_site": "B", "weight": 0.24, "fake_delta": 0.31},
        {"cue": "Double Flash out of A Short + Lamps Molly", "target_site": "A", "weight": 0.39, "fake_delta": -0.12},
        {"cue": "Showers Orb control + Sova Owl Drone A Site", "target_site": "A", "weight": 0.31, "fake_delta": -0.07},
    ],
    "Ascent": [
        {"cue": "Omen Paranoia + Jett/Yoru entry from A Main (0-18s)", "target_site": "A", "weight": 0.38, "fake_delta": -0.11},
        {"cue": "Sova Recon Dart towards A Generator Backwall", "target_site": "A", "weight": 0.28, "fake_delta": -0.07},
        {"cue": "Mid Arch Smoke + Catwalk Flash (Split Tell)", "target_site": "A", "weight": 0.22, "fake_delta": 0.08},
        {"cue": "Lone Mid Arch Smoke + noisy Bottom Mid shots", "target_site": "B", "weight": 0.25, "fake_delta": 0.29},
        {"cue": "Market Door Smoke + Tejo/Sova utility B Boat", "target_site": "B", "weight": 0.39, "fake_delta": -0.12},
        {"cue": "Kayo/Fade utility dump into B Main Logs", "target_site": "B", "weight": 0.30, "fake_delta": -0.08},
    ],
    "Haven": [
        {"cue": "Early C-Long Smoke + Drone with 1 player only", "target_site": "A", "weight": 0.27, "fake_delta": 0.35},
        {"cue": "A Sewers + A Long Pincer Flash & Heaven Smoke", "target_site": "A", "weight": 0.40, "fake_delta": -0.12},
        {"cue": "Garage Window Smoke + C-CT Smoke", "target_site": "C", "weight": 0.37, "fake_delta": -0.10},
        {"cue": "Mid Courtyard Flash + B Gong Recon", "target_site": "B", "weight": 0.36, "fake_delta": -0.06},
        {"cue": "Lone A-Heaven Smoke before 12s with silence in Sewers", "target_site": "C", "weight": 0.26, "fake_delta": 0.33},
    ],
    "Lotus": [
        {"cue": "Double Flash + Recon at A Rubble on barrier drop", "target_site": "A", "weight": 0.34, "fake_delta": -0.05},
        {"cue": "A Tree Door Molly + A Stairs Smoke", "target_site": "A", "weight": 0.35, "fake_delta": -0.11},
        {"cue": "Early A Rubble contest -> Rotating Door sound to B", "target_site": "B", "weight": 0.33, "fake_delta": 0.27},
        {"cue": "C Mound Recon + C Hall Smoke + Waterfall Molly", "target_site": "C", "weight": 0.41, "fake_delta": -0.12},
        {"cue": "B Pillar Flash + Upper Site Smoke", "target_site": "B", "weight": 0.35, "fake_delta": -0.07},
    ],
}


def _pt_offset(base: Point2D, dx: float, dy: float) -> Point2D:
    return Point2D(
        x=round(max(2.0, min(98.0, base.x + dx)), 2),
        y=round(max(2.0, min(98.0, base.y + dy)), 2),
    )


def _generate_cast_templates(map_name: MapName) -> List[Tuple[Side, AbilityCategory, Point2D, str, bool]]:
    if map_name == "Bind":
        return [
            ("Attack", "smoke", Point2D(x=21, y=71), "bind_b_elbow", True),
            ("Attack", "smoke", Point2D(x=24, y=68), "bind_b_backsite", False),
            ("Attack", "flash", Point2D(x=18, y=58), "bind_b_garden", True),
            ("Attack", "recon", Point2D(x=19, y=54), "bind_b_site", True),
            ("Attack", "molly", Point2D(x=39, y=53), "bind_b_hookah", True),
            ("Attack", "smoke", Point2D(x=70, y=66), "bind_a_heaven", False),
            ("Attack", "flash", Point2D(x=66, y=57), "bind_a_short", True),
            ("Attack", "molly", Point2D(x=64, y=46), "bind_a_lamps", True),
            ("Defense", "smoke", Point2D(x=26, y=24), "bind_b_garden", False),
            ("Defense", "smoke", Point2D(x=72, y=22), "bind_a_short", False),
            ("Defense", "flash", Point2D(x=34, y=31), "bind_b_hookah", True),
            ("Defense", "recon", Point2D(x=75, y=17), "bind_a_showers", True),
        ]
    if map_name == "Ascent":
        return [
            ("Attack", "smoke", Point2D(x=76, y=64), "ascent_a_heaven", False),
            ("Attack", "smoke", Point2D(x=74, y=62), "ascent_a_tree", True),
            ("Attack", "flash", Point2D(x=78, y=55), "ascent_a_main", True),
            ("Attack", "recon", Point2D(x=79, y=52), "ascent_a_site", True),
            ("Attack", "smoke", Point2D(x=49, y=64), "ascent_mid_top", False),
            ("Attack", "flash", Point2D(x=52, y=61), "ascent_mid_catwalk", True),
            ("Attack", "smoke", Point2D(x=24, y=62), "ascent_mid_market", False),
            ("Attack", "molly", Point2D(x=22, y=46), "ascent_b_site", True),
            ("Defense", "smoke", Point2D(x=75, y=26), "ascent_a_main", False),
            ("Defense", "molly", Point2D(x=34, y=36), "ascent_mid_market", False),
            ("Defense", "recon", Point2D(x=21, y=24), "ascent_b_main", True),
        ]
    if map_name == "Haven":
        return [
            ("Attack", "smoke", Point2D(x=81, y=66), "haven_a_heaven", False),
            ("Attack", "flash", Point2D(x=83, y=57), "haven_a_long", True),
            ("Attack", "recon", Point2D(x=70, y=50), "haven_a_site", True),
            ("Attack", "smoke", Point2D(x=18, y=68), "haven_c_ct", False),
            ("Attack", "flash", Point2D(x=17, y=60), "haven_c_long", True),
            ("Attack", "molly", Point2D(x=37, y=56), "haven_garage", True),
            ("Defense", "smoke", Point2D(x=20, y=24), "haven_c_long", False),
            ("Defense", "smoke", Point2D(x=50, y=28), "haven_mid_window", False),
            ("Defense", "recon", Point2D(x=79, y=18), "haven_a_long", True),
        ]
    return [
        ("Attack", "flash", Point2D(x=81, y=66), "lotus_a_rubble", True),
        ("Attack", "recon", Point2D(x=80, y=60), "lotus_a_site", True),
        ("Attack", "smoke", Point2D(x=76, y=58), "lotus_a_stairs", False),
        ("Attack", "molly", Point2D(x=72, y=49), "lotus_a_tree", True),
        ("Attack", "smoke", Point2D(x=21, y=65), "lotus_c_hall", False),
        ("Attack", "flash", Point2D(x=19, y=58), "lotus_c_mound", True),
        ("Defense", "flash", Point2D(x=78, y=38), "lotus_a_rubble", True),
        ("Defense", "smoke", Point2D(x=50, y=29), "lotus_b_pillar", False),
        ("Defense", "recon", Point2D(x=21, y=26), "lotus_c_mound", True),
    ]


def build_bundled_ability_casts(team_id: str, map_name: MapName) -> List[GridAbilityCastEvent]:
    meta = TEAMS_METADATA.get(team_id, TEAMS_METADATA["SEN"])
    topo = MAP_TOPOLOGIES[map_name]
    callouts_by_id = {c.id: c for c in topo.callouts}
    templates = _generate_cast_templates(map_name)

    events: List[GridAbilityCastEvent] = []
    team_seed = sum(ord(ch) for ch in team_id)
    for idx, (side, cat, origin, target_id, has_eng) in enumerate(templates):
        target_zone = callouts_by_id[target_id]
        player_name, agent_name, ab_id, ab_name = _resolve_consistent_caster(meta, cat)
        repeats = (
            3
            if (team_id in ("PRX", "G2") and cat == "flash")
            or (team_id in ("SEN", "NRG") and cat == "smoke")
            or (team_id == "FNC" and cat in ("smoke", "recon"))
            else 2
        )
        for rep in range(repeats):
            jitter_x = ((idx * 3 + rep * 5 + team_seed) % 5 - 2) * 1.1
            jitter_y = ((idx * 7 + rep * 3 + team_seed) % 5 - 2) * 1.1
            cast_pt = _pt_offset(origin, jitter_x, jitter_y)
            round_num = ((idx * 2 + rep * 3) % 22) + 1
            base_time = 6.5 if (team_id in ("PRX", "G2") and cat == "flash") else (14.0 + (idx % 5) * 4.5 + rep * 2.0)

            include_aim = rep % 2 == 0
            aim_deg = round(bearing_deg(cast_pt, target_zone.center) + ((rep - 1) * 3.5), 1) if include_aim else None

            cues: List[EngagementCue] = []
            if has_eng:
                eng_pt = _pt_offset(target_zone.center, jitter_x * 0.6, jitter_y * 0.6)
                cues.append(
                    EngagementCue(
                        delta_sec=round(2.1 + (rep * 1.1), 2),
                        event_type="flash_assist" if cat == "flash" else ("kill" if rep == 0 else "damage_contact"),
                        location=eng_pt,
                        actor_team_id=team_id,
                    )
                )

            events.append(
                GridAbilityCastEvent(
                    event_id=f"agg_{team_id.lower()}_{map_name.lower()}_{idx}_{rep}",
                    series_id=f"vct_agg_{team_id.lower()}_{map_name.lower()}",
                    map_name=map_name,
                    round_number=round_num,
                    timestamp_sec=round(base_time, 1),
                    team_id=team_id,
                    team_name=meta["team_name"],
                    player_name=player_name,
                    agent=agent_name,
                    side=side,
                    ability_id=ab_id,
                    ability_name=ab_name,
                    ability_category=cat,
                    cast_origin=cast_pt,
                    aim_direction_deg=aim_deg,
                    subsequent_engagements=cues,
                )
            )
    return events


def build_bundled_economy_rounds(team_id: str, map_name: MapName) -> List[RoundEconomyRecord]:
    meta = TEAMS_METADATA.get(team_id, TEAMS_METADATA["SEN"])
    topo = MAP_TOPOLOGIES[map_name]
    lanes = topo.op_lanes
    sites = [s for s in topo.sites if s != "Mid"]
    cues_catalog = MAP_EARLY_CUES[map_name]

    records: List[RoundEconomyRecord] = []
    for r_idx in range(1, 37):
        round_in_match = ((r_idx - 1) % 24) + 1
        side: Side = "Defense" if round_in_match <= 12 else "Attack"
        is_pistol = round_in_match in (1, 13)
        is_round2 = round_in_match in (2, 14)
        is_round3 = round_in_match in (3, 15)

        if is_pistol:
            p_bank, t_bank, loss = 800, 800, 0
            weapon, tier = "Sheriff/Classic", "eco"
        elif is_round2:
            p_bank, t_bank, loss = 3100, 2950, 0
            if team_id in ("PRX", "G2", "C9"):
                weapon, tier = "Outlaw", "semi_buy"
            else:
                weapon, tier = "Spectre/Stinger", "semi_buy"
        elif is_round3:
            p_bank, t_bank, loss = 3450, 3200, 1
            if team_id in ("PRX", "G2") and r_idx % 4 != 0:
                weapon, tier = "Outlaw", "force"
            elif team_id in ("SEN", "C9") and r_idx % 2 == 0:
                weapon, tier = "Outlaw", "semi_buy"
            else:
                weapon, tier = "Bulldog/Guardian", "semi_buy"
        else:
            cycle = r_idx % 6
            if cycle == 0:
                p_bank, t_bank, loss = 2100, 1950, 2
                weapon, tier = "Sheriff/Classic", "eco"
            elif cycle == 1 and team_id in ("PRX", "G2"):
                p_bank, t_bank, loss = 3300, 3100, 1
                weapon, tier = "Outlaw", "force"
            else:
                p_bank = 4750 + ((r_idx * 350) % 2400)
                t_bank = 4300 + ((r_idx * 250) % 1800)
                loss = 0
                wants_op_def = (
                    (team_id in ("SEN", "G2", "NRG") and side == "Defense" and (r_idx % 5 != 0))
                    or (team_id in ("PRX", "C9") and side == "Defense" and (r_idx % 3 != 0))
                    or (team_id in ("FNC", "C9_GC") and side == "Defense" and (r_idx % 2 == 0))
                )
                wants_op_atk = team_id in ("PRX", "SEN", "G2") and side == "Attack" and (r_idx % 4 == 0)
                if p_bank >= 4700 and (wants_op_def or wants_op_atk):
                    weapon, tier = "Operator", "operator_rig"
                elif team_id == "NRG" and map_name in ("Ascent", "Lotus") and side == "Defense" and r_idx % 4 == 0:
                    weapon, tier = "Odin", "rifle"
                else:
                    weapon, tier = "Vandal/Phantom", "rifle"

        hold_lane = None
        hold_pos = None
        first_contact = round(13.5 + (r_idx % 6) * 2.1, 1)
        if side == "Defense":
            lane_pick = lanes[0] if (r_idx % 10 < 6) else (lanes[1] if (r_idx % 10 < 9) else lanes[-1])
            hold_lane = lane_pick.name
            hold_pos = lane_pick.holder_origin
            if weapon in ("Operator", "Outlaw"):
                first_contact = round(6.8 + (r_idx % 4) * 1.4, 1) if team_id in ("SEN", "PRX", "G2") else round(10.2 + (r_idx % 4) * 1.5, 1)

        exec_site = sites[r_idx % len(sites)]
        if team_id in ("SEN", "G2") and map_name == "Bind" and r_idx % 3 != 0:
            exec_site = "B"
        elif team_id in ("PRX", "NRG") and map_name == "Lotus" and r_idx % 3 != 0:
            exec_site = "A"

        was_fake = (team_id in ("FNC", "G2") and (r_idx % 5 in (0, 2))) or (team_id not in ("FNC", "G2") and (r_idx % 6 == 0))
        matching_cues = [str(c["cue"]) for c in cues_catalog if c["target_site"] == exec_site]
        picked_cues = matching_cues[:2] if matching_cues else [str(cues_catalog[0]["cue"])]

        rot_sec = (
            round(7.4 + (r_idx % 3) * 1.1, 1)
            if team_id in ("PRX", "G2")
            else (round(11.8 + (r_idx % 3) * 1.3, 1) if team_id == "FNC" else round(9.2 + (r_idx % 3) * 1.2, 1))
        )

        records.append(
            RoundEconomyRecord(
                series_id=f"vct_agg_{team_id.lower()}_{map_name.lower()}_{(r_idx - 1) // 12 + 1}",
                map_name=map_name,
                round_number=round_in_match,
                side=side,
                team_id=team_id,
                team_name=meta["team_name"],
                primary_op_player=meta["op_player"],
                primary_op_agent=meta["op_agent"],
                player_bank=p_bank,
                team_avg_bank=t_bank,
                loss_streak=loss,
                post_timeout=(round_in_match in (5, 10, 18)),
                weapon_purchased=weapon,  # type: ignore[arg-type]
                buy_tier=tier,  # type: ignore[arg-type]
                opening_hold_lane=hold_lane,
                opening_hold_pos=hold_pos,
                first_contact_sec=first_contact,
                executed_site=exec_site,
                was_fake=was_fake,
                round_won=(r_idx % 3 != 0),
                defender_rotation_sec=rot_sec,
                early_utility_cues=picked_cues,
            )
        )
    return records
