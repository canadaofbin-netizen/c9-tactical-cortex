export type MapName = 'Ascent' | 'Bind' | 'Haven' | 'Lotus';
export type Side = 'Attack' | 'Defense';
export type AbilityCategory = 'smoke' | 'flash' | 'recon' | 'molly' | 'trap' | 'barrier';
export type BuyTier = 'eco' | 'semi_buy' | 'force' | 'rifle' | 'operator_rig';

export interface Point2D {
  x: number;
  y: number;
}

export interface MapCalloutZone {
  id: string;
  name: string;
  site: 'A' | 'B' | 'C' | 'Mid' | 'Spawn';
  zone_type: 'choke' | 'site' | 'corner' | 'lane' | 'elevation' | 'plant';
  center: Point2D;
  radius: number;
  tactical_tags: string[];
}

export interface SightlineLane {
  id: string;
  name: string;
  site: string;
  holder_origin: Point2D;
  watch_target: Point2D;
  counter_smoke_callout: string;
  counter_flash_callout: string;
}

export interface WallSegment {
  start: Point2D;
  end: Point2D;
}

export interface MapTopology {
  map_name: MapName;
  subtitle: string;
  sites: string[];
  callouts: MapCalloutZone[];
  op_lanes: SightlineLane[];
  walls: WallSegment[];
  world_bounds: Record<string, number>;
}

export interface CandidateLandingZone {
  callout_id: string;
  callout_name: string;
  center: Point2D;
  probability: number;
  physics_score: number;
  affordance_score: number;
  engagement_score: number;
}

export interface InferredUtilityLanding {
  event_id: string;
  round_number: number;
  timestamp_sec: number;
  team_id: string;
  player_name: string;
  agent: string;
  side: Side;
  ability_id: string;
  ability_name: string;
  ability_category: AbilityCategory;
  cast_origin: Point2D;
  inferred_center: Point2D;
  primary_callout: string;
  confidence: number;
  confidence_tier: 'HIGH' | 'MEDIUM' | 'EXPLORATORY';
  radius_68: number;
  radius_90: number;
  cone_angle_deg: number;
  cone_spread_deg: number;
  cone_length: number;
  used_engagement_update: boolean;
  candidates: CandidateLandingZone[];
  inference_rationale: string;
}

export interface UtilityHotspotSummary {
  callout_name: string;
  ability_category: AbilityCategory;
  top_agent: string;
  top_ability: string;
  side: Side;
  cast_count: number;
  share_pct: number;
  mean_confidence: number;
  sample_origin: Point2D;
  target_center: Point2D;
  coach_note: string;
}

export interface HoldLaneStat {
  lane_id: string;
  lane_name: string;
  site: string;
  hold_count: number;
  share_pct: number;
  opening_kill_rate: number;
  holder_origin: Point2D;
  watch_target: Point2D;
  counter_smoke: string;
  counter_flash: string;
}

export interface OperatorTriggerProfile {
  team_id: string;
  team_name: string;
  map_name: MapName;
  primary_operator_player: string;
  primary_agent: string;
  total_defense_gun_rounds: number;
  overall_sniper_rate: number;
  rich_rifle_op_rate: number;
  round3_outlaw_rate: number;
  bank_threshold_credits: number;
  avg_first_contact_sec: number;
  top_hold_lanes: HoldLaneStat[];
  coach_5s_callout: string;
  counter_utility_protocol: string[];
}

export interface EconomyBuyPredictionRequest {
  team_id: string;
  map_name: MapName;
  round_number: number;
  side: Side;
  primary_player_bank: number;
  team_avg_bank: number;
  loss_streak: number;
  post_timeout: boolean;
}

export interface EconomyBuyPredictionResponse {
  team_id: string;
  team_name: string;
  map_name: MapName;
  primary_player: string;
  primary_agent: string;
  threat_banner:
    | 'CRITICAL OPERATOR THREAT'
    | 'OUTLAW ANTI-ECO TRAP'
    | 'HEAVY ODIN WALLBANG ALERT'
    | 'STANDARD RIFLE SETUP'
    | 'LOW-ECON FORCE / ECO';
  weapon_probabilities: Record<string, number>;
  predicted_primary_weapon: string;
  predicted_hold_lane: string;
  predicted_hold_origin: Point2D;
  predicted_watch_target: Point2D;
  coach_5s_callout: string;
  counter_utility_steps: string[];
}

export interface SiteHitPredictionRequest {
  team_id: string;
  map_name: MapName;
  buy_tier: BuyTier;
  observed_cues: string[];
}

export interface SiteHitPredictionResponse {
  team_id: string;
  team_name: string;
  map_name: MapName;
  site_probabilities: Record<string, number>;
  most_likely_site: string;
  fake_probability: number;
  expected_exec_time_sec: number;
  expected_defender_rotation_sec: number;
  coach_rotation_call: string;
  cue_impact_notes: string[];
}

export interface CoachTimeoutCard {
  id: string;
  category: 'OPERATOR ALERT' | 'UTILITY HABIT' | 'EXEC / FAKE TELL' | 'ANTI-ECO TRAP';
  urgency: 'CRITICAL' | 'HIGH' | 'TACTICAL';
  headline_5s: string;
  trigger_when: string;
  c9_counter_action: string;
  evidence_stat: string;
  sample_size: number;
}

export interface TeamTendencyMetrics {
  team_id: string;
  team_name: string;
  region: string;
  archetype: string;
  early_aggression: number;
  operator_dependency: number;
  utility_exec_sync: number;
  fake_conditioning_rate: number;
  retake_discipline: number;
  anti_eco_outlaw_usage: number;
  signature_habit: string;
}

export interface TendencyDeltaItem {
  metric_label: string;
  primary_value: number;
  reference_value: number;
  delta: number;
  coach_takeaway: string;
}

export interface TendencyComparisonResponse {
  map_name: MapName;
  primary_team: TeamTendencyMetrics;
  reference_team: TeamTendencyMetrics;
  deltas: TendencyDeltaItem[];
  matchup_gameplan_5s: string;
  exploitable_gaps: string[];
}

export interface ScoutingDashboardBundle {
  grid_connection_mode: string;
  grid_supported_endpoints: string[];
  selected_team_id: string;
  selected_team_name: string;
  selected_map: MapName;
  available_teams: Array<Record<string, string>>;
  available_maps: MapName[];
  map_topology: MapTopology;
  timeout_callouts: CoachTimeoutCard[];
  inferred_cast_events: InferredUtilityLanding[];
  utility_hotspots: UtilityHotspotSummary[];
  operator_profile: OperatorTriggerProfile;
  default_buy_prediction: EconomyBuyPredictionResponse;
  default_site_prediction: SiteHitPredictionResponse;
  available_early_cues: string[];
  tendency_comparison: TendencyComparisonResponse;
}

export interface RealSeriesStreamResponse {
  series_id: string;
  map_name: MapName;
  streamed_cast_count: number;
  inferred_cast_events: InferredUtilityLanding[];
  utility_hotspots: UtilityHotspotSummary[];
}
