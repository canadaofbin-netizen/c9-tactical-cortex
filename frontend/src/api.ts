import {
  compareTendenciesStatic,
  inferCustomCastStatic,
  loadStaticBundle,
  loadStaticStreamSeries,
  predictEconomyBuyStatic,
  predictSiteHitStatic,
} from './staticFallback';
import {
  AbilityCategory,
  EconomyBuyPredictionRequest,
  EconomyBuyPredictionResponse,
  InferredUtilityLanding,
  MapName,
  Point2D,
  RealSeriesStreamResponse,
  ScoutingDashboardBundle,
  Side,
  SiteHitPredictionRequest,
  SiteHitPredictionResponse,
  TendencyComparisonResponse,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '';

function isStaticHostingOnly(): boolean {
  if (API_BASE) return false;
  if (typeof window !== 'undefined') {
    const params = new URLSearchParams(window.location.search);
    if (params.get('live_api') === '1') return false;
    if (window.location.hostname.endsWith('github.io')) return true;
  }
  // When built `frontend/dist` (`PROD`) is served without an explicit VITE_API_BASE_URL,
  // use direct static mode so static hosts / GitHub Pages incur 0 failed `/api/*` 404 console errors.
  return Boolean(import.meta.env.PROD);
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  if (isStaticHostingOnly()) {
    throw new Error('Direct static hosting mode');
  }
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API ${res.status}: ${detail}`);
  }
  const contentType = res.headers.get('content-type') ?? '';
  if (!contentType.includes('application/json')) {
    throw new Error('Non-JSON response (static hosting mode)');
  }
  return (await res.json()) as T;
}

export async function fetchDashboardBundle(
  teamId: string,
  mapName: MapName,
  referenceTeamId = 'C9',
): Promise<ScoutingDashboardBundle> {
  try {
    const params = new URLSearchParams({
      team_id: teamId,
      map_name: mapName,
      reference_team_id: referenceTeamId,
    });
    return await requestJson<ScoutingDashboardBundle>(`/api/dashboard?${params.toString()}`);
  } catch {
    return loadStaticBundle(teamId, mapName);
  }
}

export async function predictEconomyBuy(
  payload: EconomyBuyPredictionRequest,
): Promise<EconomyBuyPredictionResponse> {
  try {
    return await requestJson<EconomyBuyPredictionResponse>('/api/economy/predict', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  } catch {
    return predictEconomyBuyStatic(payload);
  }
}

export async function predictSiteHit(
  payload: SiteHitPredictionRequest,
): Promise<SiteHitPredictionResponse> {
  try {
    return await requestJson<SiteHitPredictionResponse>('/api/site-hit/predict', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  } catch {
    return predictSiteHitStatic(payload);
  }
}

export async function compareTendencies(
  primaryTeamId: string,
  referenceTeamId: string,
  mapName: MapName,
): Promise<TendencyComparisonResponse> {
  try {
    const params = new URLSearchParams({
      primary_team_id: primaryTeamId,
      reference_team_id: referenceTeamId,
      map_name: mapName,
    });
    return await requestJson<TendencyComparisonResponse>(`/api/tendencies/compare?${params.toString()}`);
  } catch {
    return compareTendenciesStatic(primaryTeamId, referenceTeamId, mapName);
  }
}

export async function inferCustomCast(params: {
  mapName: MapName;
  teamId: string;
  side: Side;
  category: AbilityCategory;
  origin: Point2D;
}): Promise<InferredUtilityLanding> {
  const abilityMeta: Record<AbilityCategory, { agent: string; id: string; name: string }> = {
    smoke: { agent: 'Omen', id: 'omen_dark_cover', name: 'Dark Cover' },
    flash: { agent: 'Skye', id: 'skye_guiding_light', name: 'Guiding Light' },
    recon: { agent: 'Sova', id: 'sova_recon_bolt', name: 'Recon Bolt' },
    molly: { agent: 'Viper', id: 'viper_snake_bite', name: 'Snake Bite' },
    trap: { agent: 'Cypher', id: 'cypher_trapwire', name: 'Trapwire' },
    barrier: { agent: 'Vyse', id: 'vyse_shear', name: 'Shear' },
  };
  const chosen = abilityMeta[params.category];
  try {
    return await requestJson<InferredUtilityLanding>('/api/utility/infer', {
      method: 'POST',
      body: JSON.stringify({
        event_id: `sandbox_${Date.now()}`,
        series_id: 'live_coach_sandbox',
        map_name: params.mapName,
        round_number: 7,
        timestamp_sec: 14.0,
        team_id: params.teamId,
        team_name: 'Coach Sandbox Test',
        player_name: 'CoachProbe',
        agent: chosen.agent,
        side: params.side,
        ability_id: chosen.id,
        ability_name: chosen.name,
        ability_category: params.category,
        cast_origin: params.origin,
        aim_direction_deg: null,
        subsequent_engagements: [],
      }),
    });
  } catch {
    return inferCustomCastStatic(params);
  }
}

export async function streamOfficialGridSeries(
  seriesId: string,
  mapName: MapName,
): Promise<RealSeriesStreamResponse> {
  try {
    const params = new URLSearchParams({
      series_id: seriesId,
      map_name: mapName,
      max_casts: '40',
    });
    return await requestJson<RealSeriesStreamResponse>(`/api/grid/stream-real-series?${params.toString()}`);
  } catch {
    return loadStaticStreamSeries(seriesId, mapName);
  }
}
