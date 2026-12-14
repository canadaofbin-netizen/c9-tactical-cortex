import {
  AbilityCategory,
  CandidateLandingZone,
  EconomyBuyPredictionRequest,
  EconomyBuyPredictionResponse,
  InferredUtilityLanding,
  MapCalloutZone,
  MapName,
  Point2D,
  RealSeriesStreamResponse,
  ScoutingDashboardBundle,
  Side,
  SiteHitPredictionRequest,
  SiteHitPredictionResponse,
  TendencyComparisonResponse,
} from './types';

/**
 * 100% Client-Side Static Fallback Engine for GitHub Pages Live Demo Deployment.
 * Mirrors exact VALORANT shop credit rules (Pistol R1/R13 = 800, Outlaw = 2400,
 * Vandal/Phantom = 2900, Operator = 4700, strict 1.00 probability simplex) and
 * the 4-factor Python Bayesian spatial utility landing posterior (`utility_inference.py`).
 */

const bundleCache = new Map<string, ScoutingDashboardBundle>();

function agentEscapeMechanic(agent: string): string {
  const low = agent.trim().toLowerCase();
  const mapping: Record<string, string> = {
    jett: 'Jett Tailwind dash',
    yoru: 'Yoru Gatecrash TP',
    chamber: 'Chamber Rendezvous TP',
    neon: 'Neon High Gear slide',
    waylay: 'Waylay Refract recall',
    raze: 'Raze Blast Pack satchel',
    reyna: 'Reyna Dismiss',
  };
  return mapping[low] ?? `${agent} reposition ability`;
}

export async function loadStaticBundle(
  teamId: string,
  mapName: MapName,
): Promise<ScoutingDashboardBundle> {
  const key = `${teamId}_${mapName}`;
  const cached = bundleCache.get(key);
  if (cached) return cached;
  const res = await fetch(`./static_api/dashboard_${teamId}_${mapName}.json`);
  if (!res.ok) {
    throw new Error(`Static bundle missing for ${key}`);
  }
  const data = (await res.json()) as ScoutingDashboardBundle;
  bundleCache.set(key, data);
  return data;
}

export async function loadStaticStreamSeries(
  seriesId: string,
  mapName: MapName,
): Promise<RealSeriesStreamResponse> {
  try {
    const res = await fetch(`./static_api/stream_${seriesId}_${mapName}.json`);
    if (res.ok) {
      return (await res.json()) as RealSeriesStreamResponse;
    }
  } catch {
    // fallback below
  }
  const fallback = await loadStaticBundle('SEN', mapName);
  return {
    series_id: seriesId,
    map_name: mapName,
    streamed_cast_count: fallback.inferred_cast_events.length,
    inferred_cast_events: fallback.inferred_cast_events,
    utility_hotspots: fallback.utility_hotspots,
  };
}

export async function predictEconomyBuyStatic(
  req: EconomyBuyPredictionRequest,
): Promise<EconomyBuyPredictionResponse> {
  const bundle = await loadStaticBundle(req.team_id, req.map_name);
  const profile = bundle.operator_profile;
  const topLane = profile.top_hold_lanes[0];
  const isPistol = req.round_number === 1 || req.round_number === 13;
  const pBank = isPistol ? 800 : req.primary_player_bank;
  const tBank = isPistol ? 800 : req.team_avg_bank;
  const escapePhrase = agentEscapeMechanic(profile.primary_agent);

  let rawProbs: Record<string, number>;
  if (isPistol || pBank < 1600) {
    rawProbs = {
      Operator: 0,
      Outlaw: 0,
      'Vandal/Phantom': 0,
      'Bulldog/Spectre': isPistol ? 0 : 0.08,
      'Sheriff/Classic': isPistol ? 1.0 : 0.92,
    };
  } else if (pBank < 2400) {
    const canHeroOutlaw = tBank >= 4500;
    const canHeroRifle = tBank >= 4700;
    const boost = req.post_timeout || req.loss_streak >= 2 ? 0.2 : 0;
    const smgProb = 0.34 + boost;
    const outlawProb = canHeroOutlaw ? 0.05 : 0;
    const rifleProb = canHeroRifle ? 0.08 : 0;
    const ecoProb = Math.max(0.05, 1.0 - smgProb - outlawProb - rifleProb);
    rawProbs = {
      Operator: 0,
      Outlaw: outlawProb,
      'Vandal/Phantom': rifleProb,
      'Bulldog/Spectre': smgProb,
      'Sheriff/Classic': ecoProb,
    };
  } else if (pBank < 2900) {
    const outlawBase = Math.min(0.68, Math.max(0.1, (profile.round3_outlaw_rate / 100) * 0.75));
    const outlawProb =
      [2, 3, 14, 15].includes(req.round_number) || req.post_timeout
        ? Math.min(0.72, outlawBase + 0.12)
        : outlawBase;
    const rifleProb = tBank >= 4700 ? 0.1 : 0;
    const smgProb = Math.max(0.18, 0.72 - outlawProb - rifleProb);
    const ecoProb = Math.max(0.05, 1.0 - outlawProb - rifleProb - smgProb);
    rawProbs = {
      Operator: 0,
      Outlaw: outlawProb,
      'Vandal/Phantom': rifleProb,
      'Bulldog/Spectre': smgProb,
      'Sheriff/Classic': ecoProb,
    };
  } else if (pBank < 4700) {
    const outlawBase = Math.min(0.82, Math.max(0.14, profile.round3_outlaw_rate / 100));
    const outlawProb = [2, 3, 14, 15].includes(req.round_number)
      ? Math.min(0.84, outlawBase + 0.14)
      : tBank < 3500
        ? Math.min(0.75, outlawBase + 0.05)
        : Math.max(0.1, outlawBase * 0.42);
    const rifleProb = Math.max(
      0.12,
      Math.min(0.82, (1 - outlawProb) * (pBank >= 3900 ? 0.85 : 0.45)),
    );
    const smgProb = Math.max(0.03, 0.96 - outlawProb - rifleProb);
    const ecoProb = Math.max(0, 1 - outlawProb - rifleProb - smgProb);
    rawProbs = {
      Operator: 0,
      Outlaw: outlawProb,
      'Vandal/Phantom': rifleProb,
      'Bulldog/Spectre': smgProb,
      'Sheriff/Classic': ecoProb,
    };
  } else {
    let baseOp = profile.rich_rifle_op_rate / 100;
    if (req.side === 'Attack') baseOp *= 0.38;
    if (req.post_timeout) baseOp = Math.min(0.9, baseOp + 0.08);
    if (tBank < 3700) baseOp *= 0.72;
    const opProb = Math.max(0.08, Math.min(0.9, baseOp));
    rawProbs = {
      Operator: opProb,
      Outlaw: 0.05,
      'Vandal/Phantom': Math.max(0.04, 0.93 - opProb),
      'Bulldog/Spectre': 0.02,
      'Sheriff/Classic': 0,
    };
  }

  // Strict 1.00 probability simplex normalization
  const rawTotal = Object.values(rawProbs).reduce((a, b) => a + b, 0) || 1;
  const probs: Record<string, number> = {};
  let topWeapon = 'Vandal/Phantom';
  let bestVal = -1;
  for (const [w, val] of Object.entries(rawProbs)) {
    const rounded = Number((val / rawTotal).toFixed(2));
    probs[w] = rounded;
    if (rounded > bestVal) {
      bestVal = rounded;
      topWeapon = w;
    }
  }
  const roundedSum = Object.values(probs).reduce((a, b) => a + b, 0);
  const drift = Number((1.0 - roundedSum).toFixed(2));
  probs[topWeapon] = Number(Math.max(0, probs[topWeapon] + drift).toFixed(2));

  let banner: EconomyBuyPredictionResponse['threat_banner'] = 'STANDARD RIFLE SETUP';
  let callout = `TIMEOUT CALL: Expect Vandal/Phantom setup (${Math.round(probs['Vandal/Phantom'] * 100)}%). Contest ${topLane.counter_flash} with trade spacing.`;
  let steps = profile.counter_utility_protocol;

  if (probs.Operator >= 0.5) {
    banner = 'CRITICAL OPERATOR THREAT';
    callout = `TIMEOUT CALL: ${profile.primary_operator_player} has ${pBank} creds -> ${Math.round(probs.Operator * 100)}% Operator probability on ${topLane.lane_name}. Smoke ${topLane.counter_smoke} immediately & flash ${topLane.counter_flash}!`;
  } else if (probs.Outlaw >= 0.42) {
    banner = 'OUTLAW ANTI-ECO TRAP';
    callout = `TIMEOUT CALL: ${profile.primary_operator_player} at ${pBank} creds -> ${Math.round(probs.Outlaw * 100)}% Outlaw (2400c) trap risk at ${topLane.counter_flash}. One body-shot kills Light Shields — buy Heavy Shields!`;
    steps = [
      'Upgrade to Heavy Shields (150 HP); Outlaw 1-taps 125 HP Light Shields.',
      `Avoid dry long-corridor 1v1s on ${topLane.lane_name}.`,
      `Pop-flash ${topLane.counter_flash} to force ${escapePhrase} off angle.`,
    ];
  } else if (probs['Vandal/Phantom'] < 0.45) {
    banner = 'LOW-ECON FORCE / ECO';
    callout = `TIMEOUT CALL: Low opponent economy (${isPistol ? 'Pistol 800c reset' : `${pBank}c`}) -> Sidearm/SMG stack risk. Drone close corners — zero solo pushes!`;
    steps = [
      'Group 3-2 at long range where Vandal/Phantom out-duels Sheriffs/Stingers.',
      'Mandatory recon/drone clear on close rat corners (Lamps / Hookah / Tree / Garage) to deny free gun upgrades.',
    ];
  }

  return {
    team_id: req.team_id,
    team_name: profile.team_name,
    map_name: req.map_name,
    primary_player: profile.primary_operator_player,
    primary_agent: profile.primary_agent,
    threat_banner: banner,
    weapon_probabilities: probs,
    predicted_primary_weapon: topWeapon,
    predicted_hold_lane: topLane.lane_name,
    predicted_hold_origin: topLane.holder_origin,
    predicted_watch_target: topLane.watch_target,
    coach_5s_callout: callout,
    counter_utility_steps: steps,
  };
}

export async function predictSiteHitStatic(
  req: SiteHitPredictionRequest,
): Promise<SiteHitPredictionResponse> {
  const bundle = await loadStaticBundle(req.team_id, req.map_name);
  const base = bundle.default_site_prediction;
  const raw: Record<string, number> = { ...base.site_probabilities };
  let fakeProb = base.fake_probability;
  const notes: string[] = [];

  for (const cue of req.observed_cues) {
    const lower = cue.toLowerCase();
    const isFakeCue = lower.includes('lone') || lower.includes('1 player') || lower.includes('rotating door');
    const targetSite =
      lower.includes(' c ') || lower.includes('c-') || lower.includes('garage')
        ? raw.C !== undefined
          ? 'C'
          : 'B'
        : lower.includes(' b ') || lower.includes('hookah') || lower.includes('market') || lower.includes('gong')
          ? 'B'
          : 'A';

    if (isFakeCue) {
      const oppSite = Object.keys(raw).find((s) => s !== targetSite) ?? targetSite;
      raw[oppSite] = (raw[oppSite] ?? 0.33) * 1.65;
      fakeProb = Math.min(0.86, fakeProb + 0.3);
      notes.push(`FAKE TELL DETECTED: '${cue}' shifts pressure toward ${oppSite}-Site & raises Fake Alert.`);
    } else if (raw[targetSite] !== undefined) {
      raw[targetSite] *= 1.85;
      fakeProb = Math.max(0.08, fakeProb - 0.08);
      notes.push(`COMMIT TELL: '${cue}' reinforces ${targetSite}-Site execution.`);
    }
  }

  const total = Object.values(raw).reduce((a, b) => a + b, 0) || 1;
  const siteProbs: Record<string, number> = {};
  let topSite = base.most_likely_site;
  let topVal = -1;
  for (const [s, val] of Object.entries(raw)) {
    const p = Number((val / total).toFixed(2));
    siteProbs[s] = p;
    if (p > topVal) {
      topVal = p;
      topSite = s;
    }
  }
  const siteDrift = Number((1.0 - Object.values(siteProbs).reduce((a, b) => a + b, 0)).toFixed(2));
  siteProbs[topSite] = Number(Math.max(0, siteProbs[topSite] + siteDrift).toFixed(2));

  const execTime =
    req.buy_tier === 'eco' || req.buy_tier === 'force'
      ? Math.max(15, base.expected_exec_time_sec - 9)
      : base.expected_exec_time_sec;

  const call =
    fakeProb >= 0.42
      ? `HOLD ANCHORS (${Math.round(fakeProb * 100)}% Fake Probability): Keep 1 anchor locked on ${topSite}-Site until Spike carrier is spotted!`
      : `EARLY ROTATE TO ${topSite}-SITE (${Math.round((siteProbs[topSite] ?? 0.5) * 100)}% Hit Probability, Low ${Math.round(fakeProb * 100)}% Fake Risk): Pre-stack 3 defenders toward ${topSite} before ${execTime}s.`;

  return {
    ...base,
    site_probabilities: siteProbs,
    most_likely_site: topSite,
    fake_probability: Number(fakeProb.toFixed(2)),
    expected_exec_time_sec: execTime,
    coach_rotation_call: call,
    cue_impact_notes: notes.length > 0 ? notes : base.cue_impact_notes,
  };
}

export async function compareTendenciesStatic(
  primaryTeamId: string,
  referenceTeamId: string,
  mapName: MapName,
): Promise<TendencyComparisonResponse> {
  const primaryBundle = await loadStaticBundle(primaryTeamId, mapName);
  if (referenceTeamId === primaryBundle.tendency_comparison.reference_team.team_id) {
    return primaryBundle.tendency_comparison;
  }
  const refBundle = await loadStaticBundle(referenceTeamId, mapName);
  const p = primaryBundle.tendency_comparison.primary_team;
  const r = refBundle.tendency_comparison.primary_team;
  const axes: Array<[string, number, number]> = [
    ['Early Choke Aggression (0-15s)', p.early_aggression, r.early_aggression],
    ['Operator Sightline Dependency', p.operator_dependency, r.operator_dependency],
    ['Utility-to-Entry Sync', p.utility_exec_sync, r.utility_exec_sync],
    ['Fake Utility Conditioning', p.fake_conditioning_rate, r.fake_conditioning_rate],
    ['Post-Plant / Retake Discipline', p.retake_discipline, r.retake_discipline],
    ['Round-3 / Bonus Outlaw Trap', p.anti_eco_outlaw_usage, r.anti_eco_outlaw_usage],
  ];
  const deltas = axes.map(([label, pv, rv]) => ({
    metric_label: label,
    primary_value: pv,
    reference_value: rv,
    delta: Number((pv - rv).toFixed(1)),
    coach_takeaway: `${p.team_id} ${pv} vs ${r.team_id} ${rv}`,
  }));
  const biggest = [...deltas].sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))[0];
  return {
    map_name: mapName,
    primary_team: p,
    reference_team: r,
    deltas,
    matchup_gameplan_5s: `${p.team_id} vs ${r.team_id} on ${mapName}: Largest swing is ${biggest.metric_label} (${biggest.primary_value} vs ${biggest.reference_value}).`,
    exploitable_gaps: primaryBundle.tendency_comparison.exploitable_gaps,
  };
}

// Exact 1:1 TypeScript port of `backend/app/utility_inference.py`
const ABILITY_PHYSICS_PRIORS: Record<AbilityCategory, [number, number, number, number]> = {
  smoke: [8.0, 36.0, 74.0, 19.0],
  flash: [3.0, 15.0, 34.0, 9.5],
  recon: [7.0, 29.0, 60.0, 14.5],
  molly: [4.0, 20.0, 44.0, 11.0],
  trap: [0.0, 6.0, 18.0, 5.5],
  barrier: [0.0, 5.0, 14.0, 4.5],
};

const CATEGORY_AFFORDANCE_TAGS: Record<AbilityCategory, string[]> = {
  smoke: ['smoke_choke'],
  flash: ['flash_clear', 'op_sightline'],
  recon: ['recon_backwall', 'recon_lane', 'plant_default'],
  molly: ['molly_corner', 'plant_default'],
  trap: ['trap_setup', 'molly_corner'],
  barrier: ['smoke_choke', 'trap_setup'],
};

function physicsRangeScore(dist: number, category: AbilityCategory): number {
  const [minR, optR, maxR, sigma] = ABILITY_PHYSICS_PRIORS[category];
  if (dist > maxR) {
    const overflow = dist - maxR;
    return Math.max(0.015, 0.12 * Math.exp(-(overflow * overflow) / 50.0));
  }
  if (dist < minR) {
    const under = minR - dist;
    return Math.max(0.18, Math.exp(-(under * under) / 36.0));
  }
  const diff = dist - optR;
  return Math.max(0.15, Math.exp(-(diff * diff) / (2.0 * sigma * sigma)));
}

function headingScore(origin: Point2D, side: Side, zone: MapCalloutZone): number {
  const dy = zone.center.y - origin.y;
  if (side === 'Attack') {
    return dy <= 4.0 ? 1.25 : 0.42;
  }
  return dy >= -6.0 ? 1.22 : 0.55;
}

function affordanceScore(category: AbilityCategory, side: Side, zone: MapCalloutZone): number {
  if (zone.tactical_tags.includes('atk_staging')) {
    return 0.18;
  }
  const pref = CATEGORY_AFFORDANCE_TAGS[category];
  const matched = pref.filter((t) => zone.tactical_tags.includes(t)).length;
  let base = 1.0 + 1.45 * matched;
  if (category === 'smoke') {
    if (side === 'Attack' && (zone.zone_type === 'elevation' || zone.zone_type === 'choke') && zone.center.y <= 38.0) {
      base *= 1.35;
    } else if (side === 'Defense' && zone.zone_type === 'choke' && zone.center.y >= 34.0) {
      base *= 1.4;
    }
  } else if (category === 'recon' && (zone.zone_type === 'site' || zone.zone_type === 'lane')) {
    base *= 1.25;
  }
  return base;
}

export async function inferCustomCastStatic(params: {
  mapName: MapName;
  teamId: string;
  side: Side;
  category: AbilityCategory;
  origin: Point2D;
}): Promise<InferredUtilityLanding> {
  const bundle = await loadStaticBundle(params.teamId, params.mapName);
  const scored = bundle.map_topology.callouts.map((z) => {
    const dist = Math.hypot(z.center.x - params.origin.x, z.center.y - params.origin.y);
    const pPhys = physicsRangeScore(dist, params.category);
    const pHead = headingScore(params.origin, params.side, z);
    const pAff = affordanceScore(params.category, params.side, z);
    return { zone: z, mass: pPhys * pHead * pAff, pPhys, pAff };
  });
  scored.sort((a, b) => b.mass - a.mass);
  const totalMass = scored.reduce((s, i) => s + i.mass, 0) || 1e-9;

  const candidates: CandidateLandingZone[] = scored.slice(0, 4).map((s) => ({
    callout_id: s.zone.id,
    callout_name: s.zone.name,
    center: s.zone.center,
    probability: Number((s.mass / totalMass).toFixed(4)),
    physics_score: Number(s.pPhys.toFixed(3)),
    affordance_score: Number(s.pAff.toFixed(3)),
    engagement_score: 1.0,
  }));

  const winner = candidates[0];
  const top3 = candidates.slice(0, 3);
  const top3Mass = top3.reduce((s, c) => s + c.probability, 0) || 1.0;
  const blendX =
    0.72 * winner.center.x +
    0.28 * (top3.reduce((s, c) => s + c.center.x * c.probability, 0) / top3Mass);
  const blendY =
    0.72 * winner.center.y +
    0.28 * (top3.reduce((s, c) => s + c.center.y * c.probability, 0) / top3Mass);
  const inferredPt: Point2D = {
    x: Number(Math.max(2, Math.min(98, blendX)).toFixed(2)),
    y: Number(Math.max(2, Math.min(98, blendY)).toFixed(2)),
  };

  const entropy = -candidates.reduce(
    (s, c) => s + c.probability * Math.log(Math.max(c.probability, 1e-6)),
    0,
  );
  const concentration = Math.max(0, Math.min(1, 1.0 - entropy / 1.45));
  const confidence = Number(Math.max(0.38, Math.min(0.96, 0.42 + 0.36 * concentration)).toFixed(2));
  const tier: InferredUtilityLanding['confidence_tier'] =
    confidence >= 0.76 ? 'HIGH' : confidence >= 0.58 ? 'MEDIUM' : 'EXPLORATORY';

  const uncertaintyScale = 1.32 - 0.72 * confidence;
  const r68 = Number(Math.max(3.8, 8.8 * uncertaintyScale).toFixed(2));
  const r90 = Number(Math.max(6.4, 14.2 * uncertaintyScale).toFixed(2));
  const angle =
    ((Math.atan2(inferredPt.y - params.origin.y, inferredPt.x - params.origin.x) * 180) / Math.PI +
      360) %
    360;
  const dist = Math.max(4.0, Math.hypot(inferredPt.x - params.origin.x, inferredPt.y - params.origin.y));
  const spread = Number(Math.max(14.0, 42.0 * uncertaintyScale).toFixed(1));

  const abilityMeta: Record<AbilityCategory, { agent: string; id: string; name: string }> = {
    smoke: { agent: 'Omen', id: 'omen_dark_cover', name: 'Dark Cover' },
    flash: { agent: 'Skye', id: 'skye_guiding_light', name: 'Guiding Light' },
    recon: { agent: 'Sova', id: 'sova_recon_bolt', name: 'Recon Bolt' },
    molly: { agent: 'Viper', id: 'viper_snake_bite', name: 'Snake Bite' },
    trap: { agent: 'Cypher', id: 'cypher_trapwire', name: 'Trapwire' },
    barrier: { agent: 'Vyse', id: 'vyse_shear', name: 'Shear' },
  };
  const chosen = abilityMeta[params.category];

  return {
    event_id: `sandbox_${Date.now()}`,
    round_number: 7,
    timestamp_sec: 14,
    team_id: params.teamId,
    player_name: 'CoachProbe',
    agent: chosen.agent,
    side: params.side,
    ability_id: chosen.id,
    ability_name: chosen.name,
    ability_category: params.category,
    cast_origin: params.origin,
    inferred_center: inferredPt,
    primary_callout: winner.callout_name,
    confidence,
    confidence_tier: tier,
    radius_68: r68,
    radius_90: r90,
    cone_angle_deg: Number(angle.toFixed(1)),
    cone_spread_deg: spread,
    cone_length: Number(dist.toFixed(2)),
    used_engagement_update: false,
    candidates,
    inference_rationale: `${chosen.agent} ${chosen.name} (${params.category}) cast from (${params.origin.x.toFixed(0)}, ${params.origin.y.toFixed(0)}); matches ${winner.callout_name} range/choke geometry (${Math.round(winner.probability * 100)}% posterior).`,
  };
}
