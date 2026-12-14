from __future__ import annotations

import pytest

from app.grid_adapter import GRIDEsportsAdapter
from app.models import EconomyBuyPredictionRequest
from app.operator_economy import build_operator_trigger_profile, predict_round_economy_buy


def test_sentinels_high_operator_trigger_when_bank_ge_4700() -> None:
    adapter = GRIDEsportsAdapter(auto_discover_stl=False)
    rounds = adapter.get_economy_rounds("SEN", "Bind")
    profile = build_operator_trigger_profile("SEN", "Bind", rounds)

    assert profile.primary_operator_player == "zekken"
    assert profile.bank_threshold_credits == 4700
    assert profile.rich_rifle_op_rate >= 70.0
    assert "4700" in profile.coach_5s_callout

    pred = predict_round_economy_buy(
        EconomyBuyPredictionRequest(
            team_id="SEN",
            map_name="Bind",
            round_number=8,
            side="Defense",
            primary_player_bank=5300,
            team_avg_bank=4600,
        ),
        profile=profile,
    )
    assert pred.threat_banner == "CRITICAL OPERATOR THREAT"
    assert pred.predicted_primary_weapon == "Operator"
    assert pred.weapon_probabilities["Operator"] >= 0.65
    assert sum(pred.weapon_probabilities.values()) == pytest.approx(1.0, abs=0.02)


def test_prx_round3_outlaw_trap_detection() -> None:
    adapter = GRIDEsportsAdapter(auto_discover_stl=False)
    rounds = adapter.get_economy_rounds("PRX", "Lotus")
    profile = build_operator_trigger_profile("PRX", "Lotus", rounds)

    assert profile.round3_outlaw_rate >= 55.0

    pred = predict_round_economy_buy(
        EconomyBuyPredictionRequest(
            team_id="PRX",
            map_name="Lotus",
            round_number=3,
            side="Defense",
            primary_player_bank=3400,
            team_avg_bank=3150,
            loss_streak=1,
        ),
        profile=profile,
    )
    assert pred.threat_banner == "OUTLAW ANTI-ECO TRAP"
    assert pred.predicted_primary_weapon == "Outlaw"
    assert "Light Shields" in pred.coach_5s_callout or "Heavy Shields" in pred.coach_5s_callout
    assert sum(pred.weapon_probabilities.values()) == pytest.approx(1.0, abs=0.02)


def test_pistol_and_broke_eco_predictions() -> None:
    adapter = GRIDEsportsAdapter(auto_discover_stl=False)
    rounds = adapter.get_economy_rounds("FNC", "Haven")
    profile = build_operator_trigger_profile("FNC", "Haven", rounds)

    pistol_pred = predict_round_economy_buy(
        EconomyBuyPredictionRequest(
            team_id="FNC",
            map_name="Haven",
            round_number=1,
            side="Defense",
            primary_player_bank=800,
            team_avg_bank=800,
        ),
        profile=profile,
    )
    assert pistol_pred.weapon_probabilities["Operator"] == 0.0
    assert pistol_pred.predicted_primary_weapon == "Sheriff/Classic"


def test_valorant_shop_credit_thresholds_halftime_reset_and_agent_escapes() -> None:
    adapter = GRIDEsportsAdapter(auto_discover_stl=False)
    g2_profile = build_operator_trigger_profile("G2", "Bind", adapter.get_economy_rounds("G2", "Bind"))
    c9gc_profile = build_operator_trigger_profile("C9_GC", "Haven", adapter.get_economy_rounds("C9_GC", "Haven"))

    # Agent-accurate escape callouts (Yoru Gatecrash TP vs Neon High Gear slide)
    assert "Yoru Gatecrash TP" in " ".join(g2_profile.counter_utility_protocol)
    assert "Neon High Gear slide" in " ".join(c9gc_profile.counter_utility_protocol)

    # 1. Low-Econ Eco (2,000 creds, team 1,950): Outlaw (2400), Rifle (2900), Op (4700) MUST all be 0.0!
    eco_2000 = predict_round_economy_buy(
        EconomyBuyPredictionRequest(
            team_id="G2",
            map_name="Bind",
            round_number=5,
            side="Defense",
            primary_player_bank=2000,
            team_avg_bank=1950,
        ),
        profile=g2_profile,
    )
    assert eco_2000.weapon_probabilities["Operator"] == 0.0
    assert eco_2000.weapon_probabilities["Outlaw"] == 0.0
    assert eco_2000.weapon_probabilities["Vandal/Phantom"] == 0.0
    assert sum(eco_2000.weapon_probabilities.values()) == pytest.approx(1.0, abs=0.01)

    # 2. Mid Force (2,600 creds < 2,900 Rifle, >= 2,400 Outlaw): Outlaw > 0, Rifle == 0, Op == 0
    mid_2600 = predict_round_economy_buy(
        EconomyBuyPredictionRequest(
            team_id="G2",
            map_name="Bind",
            round_number=3,
            side="Defense",
            primary_player_bank=2600,
            team_avg_bank=2500,
        ),
        profile=g2_profile,
    )
    assert mid_2600.weapon_probabilities["Outlaw"] > 0.0
    assert mid_2600.weapon_probabilities["Vandal/Phantom"] == 0.0
    assert mid_2600.weapon_probabilities["Operator"] == 0.0
    assert sum(mid_2600.weapon_probabilities.values()) == pytest.approx(1.0, abs=0.01)

    # 3. 4,650 creds (< 4,700 Operator threshold): Operator MUST still be strictly 0.0!
    near_op_4650 = predict_round_economy_buy(
        EconomyBuyPredictionRequest(
            team_id="G2",
            map_name="Bind",
            round_number=7,
            side="Defense",
            primary_player_bank=4650,
            team_avg_bank=4400,
        ),
        profile=g2_profile,
    )
    assert near_op_4650.weapon_probabilities["Operator"] == 0.0
    assert sum(near_op_4650.weapon_probabilities.values()) == pytest.approx(1.0, abs=0.01)

    # 4. Half-Time Round 13 Reset: snaps to 800c Pistol even if higher bank passed
    halftime_r13 = predict_round_economy_buy(
        EconomyBuyPredictionRequest(
            team_id="G2",
            map_name="Bind",
            round_number=13,
            side="Attack",
            primary_player_bank=6200,
            team_avg_bank=5400,
        ),
        profile=g2_profile,
    )
    assert halftime_r13.weapon_probabilities["Operator"] == 0.0
    assert halftime_r13.weapon_probabilities["Sheriff/Classic"] == 1.0

