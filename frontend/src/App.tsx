import React, { useEffect, useState } from 'react';
import { fetchDashboardBundle, streamOfficialGridSeries } from './api';
import { CoachCalloutBanner } from './components/CoachCalloutBanner';
import { EconomyOpPredictor } from './components/EconomyOpPredictor';
import { SiteHitSimulator } from './components/SiteHitSimulator';
import { TacticalMapCanvas } from './components/TacticalMapCanvas';
import { TendencyCompare } from './components/TendencyCompare';
import {
  InferredUtilityLanding,
  MapName,
  ScoutingDashboardBundle,
  UtilityHotspotSummary,
} from './types';

const REAL_SERIES_BY_MAP: Record<MapName, { seriesId: string; label: string }> = {
  Ascent: { seriesId: '2775984', label: 'VCT Americas: Sentinels vs Cloud9 (Ascent #2775984)' },
  Bind: { seriesId: '2819676', label: 'VCT Americas: Cloud9 Bind Match (#2819676)' },
  Haven: { seriesId: '2972883', label: 'Game Changers NA: Cloud9 GC vs FlyQuest Red (Haven #2972883)' },
  Lotus: { seriesId: '2748746', label: 'VCT Americas: NRG vs Cloud9 (Lotus #2748746)' },
};

export const App: React.FC = () => {
  const [teamId, setTeamId] = useState<string>('G2');
  const [mapName, setMapName] = useState<MapName>('Bind');
  const [activeTab, setActiveTab] = useState<'ECONOMY' | 'SITE_HIT' | 'COMPARE'>('ECONOMY');
  const [bundle, setBundle] = useState<ScoutingDashboardBundle | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [liveStreamCasts, setLiveStreamCasts] = useState<InferredUtilityLanding[] | null>(null);
  const [liveStreamHotspots, setLiveStreamHotspots] = useState<UtilityHotspotSummary[] | null>(null);
  const [liveStreamBanner, setLiveStreamBanner] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLiveStreamCasts(null);
    setLiveStreamHotspots(null);
    setLiveStreamBanner(null);

    fetchDashboardBundle(teamId, mapName, 'C9')
      .then((data) => {
        if (!cancelled) {
          setBundle(data);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load scouting bundle');
        }
      });

    return () => {
      cancelled = true;
    };
  }, [teamId, mapName]);

  const handleStreamOfficialGrid = async () => {
    if (liveStreamCasts) {
      setLiveStreamCasts(null);
      setLiveStreamHotspots(null);
      setLiveStreamBanner(null);
      return;
    }
    const target = REAL_SERIES_BY_MAP[mapName];
    try {
      const res = await streamOfficialGridSeries(target.seriesId, mapName);
      if (res.inferred_cast_events.length > 0) {
        setLiveStreamCasts(res.inferred_cast_events);
        setLiveStreamHotspots(res.utility_hotspots);
        setLiveStreamBanner(
          `STREAMING ${res.streamed_cast_count} REAL CASTS FROM ${target.label}`,
        );
      }
    } catch {
      setLiveStreamBanner('Official GRID .zst folder not mounted; showing bundled VCT dataset.');
    }
  };

  if (error) {
    return (
      <div className="app-shell">
        <div className="panel-box" style={{ borderColor: '#ff4655' }}>
          <h2>Backend Connection Error</h2>
          <p>{error}</p>
        </div>
      </div>
    );
  }

  if (!bundle) {
    return (
      <div className="app-shell">
        <div className="panel-box">Loading Cloud9 Tactical Cortex Scouting Engine...</div>
      </div>
    );
  }

  const displayedCasts = liveStreamCasts ?? bundle.inferred_cast_events;
  const displayedHotspots = liveStreamHotspots ?? bundle.utility_hotspots;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-group">
          <div className="c9-badge">CLOUD9 × JETBRAINS</div>
          <div>
            <h1 className="brand-title">C9 TACTICAL CORTEX — VALORANT 5-Second Timeout &amp; Utility Coach</h1>
            <p className="brand-subtitle">
              Category 1 Scouting • Bayesian Utility Landing Inference • Operator Bank Trigger &amp; Anti-Fake Console
            </p>
          </div>
        </div>

        <div className="controls-bar">
          <div className="control-group">
            <span className="control-label">Opponent / Cloud9 Self-Scout</span>
            <select
              aria-label="Opponent Team Selector"
              className="tactical-select"
              value={teamId}
              onChange={(e) => setTeamId(e.target.value)}
            >
              <optgroup label="Scouted VCT Opponents">
                {bundle.available_teams
                  .filter((t) => !t.team_id.startsWith('C9'))
                  .map((t) => (
                    <option key={t.team_id} value={t.team_id}>
                      {t.team_name}
                    </option>
                  ))}
              </optgroup>
              <optgroup label="Cloud9 Self-Scout (VCT &amp; Game Changers)">
                {bundle.available_teams
                  .filter((t) => t.team_id.startsWith('C9'))
                  .map((t) => (
                    <option key={t.team_id} value={t.team_id}>
                      {t.team_name}
                    </option>
                  ))}
              </optgroup>
            </select>
          </div>

          <div className="control-group">
            <span className="control-label">Tactical Map</span>
            <div className="map-pills">
              {bundle.available_maps.map((m) => (
                <button
                  key={m}
                  type="button"
                  className={`map-pill ${mapName === m ? 'active' : ''}`}
                  onClick={() => setMapName(m)}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          <div className="control-group">
            <span className="control-label">Official GRID Telemetry</span>
            <button
              type="button"
              className={`live-grid-btn ${liveStreamCasts ? 'streaming' : ''}`}
              onClick={handleStreamOfficialGrid}
            >
              {liveStreamCasts
                ? '✓ Live VCT .ZST Active (Reset)'
                : `Stream Real VCT (${mapName} #${REAL_SERIES_BY_MAP[mapName].seriesId})`}
            </button>
          </div>
        </div>
      </header>

      <div className="status-strip">
        <div>
          <span className="status-dot" />
          <strong>GRID Adapter:</strong> {bundle.grid_connection_mode}
        </div>
        <div style={{ color: liveStreamBanner ? '#34d399' : '#94a3b8', fontWeight: 700 }}>
          {liveStreamBanner ??
            `Dec 8 Coach Rule Active: Every readout compressed to <= 5-second plain-English timeout decisions`}
        </div>
      </div>

      {/* Dec 8 Judge Requirement: Immediate 5-Second Coach Callouts */}
      <CoachCalloutBanner cards={bundle.timeout_callouts} />

      {/* Main 2-Column Coach Workspace */}
      <main className="arena-grid">
        <TacticalMapCanvas
          teamId={teamId}
          topology={bundle.map_topology}
          casts={displayedCasts}
          hotspots={displayedHotspots}
          opProfile={bundle.operator_profile}
          isLiveGridStream={Boolean(liveStreamCasts)}
        />

        <div className="panel-box">
          <div className="module-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'ECONOMY'}
              className={`tab-btn ${activeTab === 'ECONOMY' ? 'active' : ''}`}
              onClick={() => setActiveTab('ECONOMY')}
            >
              1. Op &amp; Economy Predictor
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'SITE_HIT'}
              className={`tab-btn ${activeTab === 'SITE_HIT' ? 'active' : ''}`}
              onClick={() => setActiveTab('SITE_HIT')}
            >
              2. Site-Hit &amp; Fake Tell
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'COMPARE'}
              className={`tab-btn ${activeTab === 'COMPARE' ? 'active' : ''}`}
              onClick={() => setActiveTab('COMPARE')}
            >
              3. Tendency Compare
            </button>
          </div>

          {activeTab === 'ECONOMY' && (
            <EconomyOpPredictor
              teamId={teamId}
              mapName={mapName}
              opProfile={bundle.operator_profile}
              initialPrediction={bundle.default_buy_prediction}
            />
          )}

          {activeTab === 'SITE_HIT' && (
            <SiteHitSimulator
              teamId={teamId}
              mapName={mapName}
              availableCues={bundle.available_early_cues}
              initialPrediction={bundle.default_site_prediction}
            />
          )}

          {activeTab === 'COMPARE' && (
            <TendencyCompare
              primaryTeamId={teamId}
              mapName={mapName}
              availableTeams={bundle.available_teams}
              initialComparison={bundle.tendency_comparison}
            />
          )}
        </div>
      </main>
    </div>
  );
};
