from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

MapName = Literal["Ascent", "Bind", "Haven", "Lotus"]
Side = Literal["Attack", "Defense"]
AbilityCategory = Literal["smoke", "flash", "recon", "molly", "trap", "barrier"]
BuyTier = Literal["eco", "semi_buy", "force", "rifle", "operator_rig"]


class Point2D(BaseModel):
    x: float = Field(..., ge=0.0, le=100.0, description="Normalized 0-100 tactical map X coordinate")
    y: float = Field(..., ge=0.0, le=100.0, description="Normalized 0-100 tactical map Y coordinate")


class MapCalloutZone(BaseModel):
    id: str
    name: str
    site: Literal["A", "B", "C", "Mid", "Spawn"]
    zone_type: Literal["choke", "site", "corner", "lane", "elevation", "plant"]
    center: Point2D
    radius: float = Field(default=6.5, gt=0.0)
    tactical_tags: List[str] = Field(default_factory=list)


class SightlineLane(BaseModel):
    id: str
    name: str
    site: str
    holder_origin: Point2D
    watch_target: Point2D
    counter_smoke_callout: str
    counter_flash_callout: str


class WallSegment(BaseModel):
    start: Point2D
    end: Point2D


class MapTopology(BaseModel):
    map_name: MapName
    subtitle: str
    sites: List[str]
    callouts: List[MapCalloutZone]
    op_lanes: List[SightlineLane]
    walls: List[WallSegment]
    world_bounds: Dict[str, float]


class EngagementCue(BaseModel):
    delta_sec: float = Field(..., gt=0.0, le=6.0, description="Seconds after ability cast")
    event_type: Literal["kill", "flash_assist", "damage_contact", "spike_plant"]
    location: Point2D
    actor_team_id: str


class GridAbilityCastEvent(BaseModel):
    event_id: str
    series_id: str
    map_name: MapName
    round_number: int = Field(..., ge=1)
    timestamp_sec: float = Field(..., ge=0.0)
    team_id: str
    team_name: str
    player_name: str
    agent: str
    side: Side
    ability_id: str
    ability_name: str
    ability_category: AbilityCategory
    cast_origin: Point2D
    aim_direction_deg: Optional[float] = Field(
        default=None,
        description="Optional facing angle in degrees from GRID val-ability-supplements feed",
    )
    subsequent_engagements: List[EngagementCue] = Field(default_factory=list)


class RoundEconomyRecord(BaseModel):
    series_id: str
    map_name: MapName
    round_number: int = Field(..., ge=1)
    side: Side
    team_id: str
    team_name: str
    primary_op_player: str
    primary_op_agent: str
    player_bank: int = Field(..., ge=0)
    team_avg_bank: int = Field(..., ge=0)
    loss_streak: int = Field(default=0, ge=0)
    post_timeout: bool = False
    weapon_purchased: Literal[
        "Operator",
        "Outlaw",
        "Marshal",
        "Odin",
        "Vandal/Phantom",
        "Bulldog/Guardian",
        "Spectre/Stinger",
        "Sheriff/Classic",
    ]
    buy_tier: BuyTier
    opening_hold_lane: Optional[str] = None
    opening_hold_pos: Optional[Point2D] = None
    first_contact_sec: Optional[float] = None
    executed_site: str
    was_fake: bool = False
    round_won: bool
    defender_rotation_sec: Optional[float] = None
    early_utility_cues: List[str] = Field(default_factory=list)


class CandidateLandingZone(BaseModel):
    callout_id: str
    callout_name: str
    center: Point2D
    probability: float
    physics_score: float
    affordance_score: float
    engagement_score: float


class InferredUtilityLanding(BaseModel):
    event_id: str
    round_number: int
    timestamp_sec: float
    team_id: str
    player_name: str
    agent: str
    side: Side
    ability_id: str
    ability_name: str
    ability_category: AbilityCategory
    cast_origin: Point2D
    inferred_center: Point2D
    primary_callout: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_tier: Literal["HIGH", "MEDIUM", "EXPLORATORY"]
    radius_68: float
    radius_90: float
    cone_angle_deg: float
    cone_spread_deg: float
    cone_length: float
    used_engagement_update: bool
    candidates: List[CandidateLandingZone]
    inference_rationale: str


class UtilityHotspotSummary(BaseModel):
    callout_name: str
    ability_category: AbilityCategory
    top_agent: str
    top_ability: str
    side: Side
    cast_count: int
    share_pct: float
    mean_confidence: float
    sample_origin: Point2D
    target_center: Point2D
    coach_note: str


class HoldLaneStat(BaseModel):
    lane_id: str
    lane_name: str
    site: str
    hold_count: int
    share_pct: float
    opening_kill_rate: float
    holder_origin: Point2D
    watch_target: Point2D
    counter_smoke: str
    counter_flash: str


class OperatorTriggerProfile(BaseModel):
    team_id: str
    team_name: str
    map_name: MapName
    primary_operator_player: str
    primary_agent: str
    total_defense_gun_rounds: int
    overall_sniper_rate: float
    rich_rifle_op_rate: float
    round3_outlaw_rate: float
    bank_threshold_credits: int
    avg_first_contact_sec: float
    top_hold_lanes: List[HoldLaneStat]
    coach_5s_callout: str
    counter_utility_protocol: List[str]


class EconomyBuyPredictionRequest(BaseModel):
    team_id: str
    map_name: MapName
    round_number: int = Field(default=6, ge=1, le=30)
    side: Side = "Defense"
    primary_player_bank: int = Field(default=5100, ge=0, le=9000)
    team_avg_bank: int = Field(default=4400, ge=0, le=9000)
    loss_streak: int = Field(default=0, ge=0, le=5)
    post_timeout: bool = False


class EconomyBuyPredictionResponse(BaseModel):
    team_id: str
    team_name: str
    map_name: MapName
    primary_player: str
    primary_agent: str
    threat_banner: Literal[
        "CRITICAL OPERATOR THREAT",
        "OUTLAW ANTI-ECO TRAP",
        "HEAVY ODIN WALLBANG ALERT",
        "STANDARD RIFLE SETUP",
        "LOW-ECON FORCE / ECO",
    ]
    weapon_probabilities: Dict[str, float]
    predicted_primary_weapon: str
    predicted_hold_lane: str
    predicted_hold_origin: Point2D
    predicted_watch_target: Point2D
    coach_5s_callout: str
    counter_utility_steps: List[str]


class SiteHitPredictionRequest(BaseModel):
    team_id: str
    map_name: MapName
    buy_tier: BuyTier = "rifle"
    observed_cues: List[str] = Field(default_factory=list)


class SiteHitPredictionResponse(BaseModel):
    team_id: str
    team_name: str
    map_name: MapName
    site_probabilities: Dict[str, float]
    most_likely_site: str
    fake_probability: float
    expected_exec_time_sec: float
    expected_defender_rotation_sec: float
    coach_rotation_call: str
    cue_impact_notes: List[str]


class CoachTimeoutCard(BaseModel):
    id: str
    category: Literal["OPERATOR ALERT", "UTILITY HABIT", "EXEC / FAKE TELL", "ANTI-ECO TRAP"]
    urgency: Literal["CRITICAL", "HIGH", "TACTICAL"]
    headline_5s: str
    trigger_when: str
    c9_counter_action: str
    evidence_stat: str
    sample_size: int


class TeamTendencyMetrics(BaseModel):
    team_id: str
    team_name: str
    region: str
    archetype: str
    early_aggression: float
    operator_dependency: float
    utility_exec_sync: float
    fake_conditioning_rate: float
    retake_discipline: float
    anti_eco_outlaw_usage: float
    signature_habit: str


class TendencyDeltaItem(BaseModel):
    metric_label: str
    primary_value: float
    reference_value: float
    delta: float
    coach_takeaway: str


class TendencyComparisonResponse(BaseModel):
    map_name: MapName
    primary_team: TeamTendencyMetrics
    reference_team: TeamTendencyMetrics
    deltas: List[TendencyDeltaItem]
    matchup_gameplan_5s: str
    exploitable_gaps: List[str]


class ScoutingDashboardBundle(BaseModel):
    grid_connection_mode: str
    grid_supported_endpoints: List[str]
    selected_team_id: str
    selected_team_name: str
    selected_map: MapName
    available_teams: List[Dict[str, str]]
    available_maps: List[MapName]
    map_topology: MapTopology
    timeout_callouts: List[CoachTimeoutCard]
    inferred_cast_events: List[InferredUtilityLanding]
    utility_hotspots: List[UtilityHotspotSummary]
    operator_profile: OperatorTriggerProfile
    default_buy_prediction: EconomyBuyPredictionResponse
    default_site_prediction: SiteHitPredictionResponse
    available_early_cues: List[str]
    tendency_comparison: TendencyComparisonResponse
