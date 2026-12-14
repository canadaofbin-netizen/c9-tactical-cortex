import React, { useMemo, useState } from 'react';
import { inferCustomCast } from '../api';
import {
  AbilityCategory,
  InferredUtilityLanding,
  MapTopology,
  OperatorTriggerProfile,
  Side,
  UtilityHotspotSummary,
} from '../types';

interface Props {
  teamId: string;
  topology: MapTopology;
  casts: InferredUtilityLanding[];
  hotspots: UtilityHotspotSummary[];
  opProfile: OperatorTriggerProfile;
  isLiveGridStream: boolean;
}

const CAT_COLORS: Record<AbilityCategory, string> = {
  smoke: '#00aeef',
  flash: '#f59e0b',
  recon: '#a855f7',
  molly: '#ff4655',
  trap: '#10b981',
  barrier: '#14b8a6',
};

const SCALE = 6; // 0..100 -> 0..600 SVG space

function buildConePolygon(
  ox: number,
  oy: number,
  angleDeg: number,
  spreadDeg: number,
  lengthUnits: number,
): string {
  const half = (spreadDeg * Math.PI) / 360;
  const rad = (angleDeg * Math.PI) / 180;
  const len = lengthUnits * SCALE;
  const x1 = ox * SCALE;
  const y1 = oy * SCALE;
  const x2 = x1 + Math.cos(rad - half) * len;
  const y2 = y1 + Math.sin(rad - half) * len;
  const x3 = x1 + Math.cos(rad + half) * len;
  const y3 = y1 + Math.sin(rad + half) * len;
  return `${x1.toFixed(1)},${y1.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)} ${x3.toFixed(1)},${y3.toFixed(1)}`;
}

export const TacticalMapCanvas: React.FC<Props> = ({
  teamId,
  topology,
  casts,
  hotspots,
  opProfile,
  isLiveGridStream,
}) => {
  const [categoryFilter, setCategoryFilter] = useState<'ALL' | AbilityCategory>('ALL');
  const [sideFilter, setSideFilter] = useState<'ALL' | Side>('ALL');
  const [showUtilityCones, setShowUtilityCones] = useState(true);
  const [showOpHeatmap, setShowOpHeatmap] = useState(true);
  const [sandboxMode, setSandboxMode] = useState(false);
  const [sandboxCategory, setSandboxCategory] = useState<AbilityCategory>('smoke');
  const [sandboxCast, setSandboxCast] = useState<InferredUtilityLanding | null>(null);
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null);

  const visibleCasts = useMemo(() => {
    const filtered = casts.filter((c) => {
      if (categoryFilter !== 'ALL' && c.ability_category !== categoryFilter) return false;
      if (sideFilter !== 'ALL' && c.side !== sideFilter) return false;
      return true;
    });
    return filtered.slice(0, 18);
  }, [casts, categoryFilter, sideFilter]);

  const inspectedCast = useMemo(() => {
    if (sandboxCast && selectedEventId === sandboxCast.event_id) return sandboxCast;
    return (
      visibleCasts.find((c) => c.event_id === selectedEventId) ??
      sandboxCast ??
      visibleCasts[0] ??
      null
    );
  }, [visibleCasts, selectedEventId, sandboxCast]);

  const handleSvgClick = async (e: React.MouseEvent<SVGSVGElement>) => {
    if (!sandboxMode) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const normX = Math.max(2, Math.min(98, ((e.clientX - rect.left) / rect.width) * 100));
    const normY = Math.max(2, Math.min(98, ((e.clientY - rect.top) / rect.height) * 100));
    try {
      const res = await inferCustomCast({
        mapName: topology.map_name,
        teamId,
        side: sideFilter === 'Defense' ? 'Defense' : 'Attack',
        category: sandboxCategory,
        origin: { x: Number(normX.toFixed(1)), y: Number(normY.toFixed(1)) },
      });
      setSandboxCast(res);
      setSelectedEventId(res.event_id);
    } catch {
      // ignore transient sandbox click errors
    }
  };

  return (
    <div className="panel-box">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">
            {topology.map_name.toUpperCase()} — 2D Spatial Utility Landing &amp; Operator Sightline Map
          </h2>
          <p className="panel-sub">
            {isLiveGridStream
              ? 'LIVE STREAMED FROM OFFICIAL GRID .JSONL.ZST + VAL-ABILITY-SUPPLEMENTS'
              : topology.subtitle}
          </p>
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          <button
            type="button"
            className={`chip-btn ${showUtilityCones ? 'active' : ''}`}
            onClick={() => setShowUtilityCones((v) => !v)}
          >
            Utility Cones ({visibleCasts.length})
          </button>
          <button
            type="button"
            className={`chip-btn ${showOpHeatmap ? 'op-active' : ''}`}
            onClick={() => setShowOpHeatmap((v) => !v)}
          >
            Op Hold Lanes ({opProfile.top_hold_lanes.length})
          </button>
          <button
            type="button"
            className={`chip-btn ${sandboxMode ? 'sandbox-active' : ''}`}
            onClick={() => setSandboxMode((v) => !v)}
          >
            {sandboxMode ? 'Sandbox ON (Click Map)' : '+ Test Custom Cast'}
          </button>
        </div>
      </div>

      <div className="toolbar-row">
        {(['ALL', 'smoke', 'flash', 'recon', 'molly'] as const).map((cat) => (
          <button
            key={cat}
            type="button"
            className={`chip-btn ${categoryFilter === cat ? 'active' : ''}`}
            onClick={() => setCategoryFilter(cat)}
          >
            {cat === 'ALL' ? 'All Utility' : cat.toUpperCase()}
          </button>
        ))}
        <span style={{ color: '#334155' }}>|</span>
        {(['ALL', 'Attack', 'Defense'] as const).map((sd) => (
          <button
            key={sd}
            type="button"
            className={`chip-btn ${sideFilter === sd ? 'active' : ''}`}
            onClick={() => setSideFilter(sd)}
          >
            {sd === 'ALL' ? 'Both Sides' : sd}
          </button>
        ))}
        {sandboxMode && (
          <select
            aria-label="Sandbox Ability Category"
            className="tactical-select"
            style={{ padding: '4px 8px', fontSize: '0.75rem' }}
            value={sandboxCategory}
            onChange={(e) => setSandboxCategory(e.target.value as AbilityCategory)}
          >
            <option value="smoke">Probe: Omen Smoke</option>
            <option value="flash">Probe: Skye Flash</option>
            <option value="recon">Probe: Sova Recon</option>
            <option value="molly">Probe: Viper Molly</option>
          </select>
        )}
      </div>

      <div className="map-svg-wrap">
        <svg
          viewBox="0 0 600 600"
          style={{
            width: '100%',
            height: 'auto',
            display: 'block',
            cursor: sandboxMode ? 'crosshair' : 'default',
          }}
          onClick={handleSvgClick}
        >
          <defs>
            <radialGradient id="opHeatGrad" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#ff4655" stopOpacity="0.52" />
              <stop offset="65%" stopColor="#ff4655" stopOpacity="0.16" />
              <stop offset="100%" stopColor="#ff4655" stopOpacity="0" />
            </radialGradient>
          </defs>

          {/* Tactical Grid Background */}
          {[100, 200, 300, 400, 500].map((pos) => (
            <g key={pos}>
              <line x1={pos} y1={0} x2={pos} y2={600} stroke="#111d30" strokeWidth={1} />
              <line x1={0} y1={pos} x2={600} y2={pos} stroke="#111d30" strokeWidth={1} />
            </g>
          ))}

          {/* North / South Orientation Labels */}
          <text x={300} y={24} textAnchor="middle" fill="#64748b" fontSize={11} fontWeight={800}>
            DEFENDER SPAWN / CT ANCHORS (NORTH)
          </text>
          <text x={300} y={588} textAnchor="middle" fill="#64748b" fontSize={11} fontWeight={800}>
            ATTACKER SPAWN / LOBBY STAGING (SOUTH)
          </text>

          {/* Architectural Walls */}
          {topology.walls.map((w, idx) => (
            <line
              key={idx}
              x1={w.start.x * SCALE}
              y1={w.start.y * SCALE}
              x2={w.end.x * SCALE}
              y2={w.end.y * SCALE}
              stroke="#274066"
              strokeWidth={3}
              strokeLinecap="round"
            />
          ))}

          {/* Map Callouts & Bomb Sites */}
          {topology.callouts.map((zone) => {
            const cx = zone.center.x * SCALE;
            const cy = zone.center.y * SCALE;
            const isSite = zone.zone_type === 'site';
            return (
              <g key={zone.id}>
                <circle
                  cx={cx}
                  cy={cy}
                  r={zone.radius * SCALE}
                  fill={isSite ? 'rgba(0, 174, 239, 0.09)' : 'rgba(30, 47, 77, 0.22)'}
                  stroke={isSite ? '#00aeef' : '#1e3252'}
                  strokeWidth={isSite ? 1.8 : 1}
                  strokeDasharray={isSite ? undefined : '3,3'}
                />
                {isSite && (
                  <text
                    x={cx}
                    y={cy - 5}
                    textAnchor="middle"
                    fill="#38d6ff"
                    fontSize={17}
                    fontWeight={900}
                    opacity={0.9}
                    stroke="#060b13"
                    strokeWidth={3.5}
                    strokeLinejoin="round"
                    style={{ paintOrder: 'stroke' }}
                  >
                    {zone.site}
                  </text>
                )}
                <text
                  x={cx}
                  y={isSite ? cy + 12 : cy + 4}
                  textAnchor="middle"
                  fill={isSite ? '#f1f5f9' : '#cbd5e1'}
                  fontSize={10}
                  fontWeight={700}
                  stroke="#060b13"
                  strokeWidth={3.5}
                  strokeLinejoin="round"
                  style={{ paintOrder: 'stroke' }}
                >
                  {zone.name}
                </text>
              </g>
            );
          })}

          {/* Operator Hold Heatmap & Sightlines (Collision-Safe Pill Placement) */}
          {showOpHeatmap &&
            (() => {
              const occupiedBoxes: Array<{ x: number; y: number }> = topology.callouts.map((z) => ({
                x: z.center.x * SCALE,
                y: z.center.y * SCALE + (z.zone_type === 'site' ? 6 : 2),
              }));
              return opProfile.top_hold_lanes.map((lane, laneIdx) => {
                const hx = lane.holder_origin.x * SCALE;
                const hy = lane.holder_origin.y * SCALE;
                const tx = lane.watch_target.x * SCALE;
                const ty = lane.watch_target.y * SCALE;
                const heatRadius = 24 + lane.share_pct * 0.42;

                // Place badge along sightline ray & nudge clear of any callout label or prior badge
                const candidateTs = [0.38, 0.55, 0.25, 0.7];
                const perpOffsets = [0, -22, 22, -34, 34];
                const dx = tx - hx;
                const dy = ty - hy;
                const len = Math.hypot(dx, dy) || 1;
                const nx = -dy / len;
                const ny = dx / len;

                let bx = hx + dx * 0.4;
                let by = hy + dy * 0.4;
                let placed = false;
                for (const t of candidateTs) {
                  for (const pOff of perpOffsets) {
                    const cx = Math.max(42, Math.min(558, hx + dx * t + nx * pOff));
                    const cy = Math.max(28, Math.min(568, hy + dy * t + ny * pOff));
                    const clashes = occupiedBoxes.some(
                      (box) => Math.abs(box.x - cx) < 62 && Math.abs(box.y - cy) < 22,
                    );
                    if (!clashes) {
                      bx = cx;
                      by = cy;
                      placed = true;
                      break;
                    }
                  }
                  if (placed) break;
                }
                if (!placed) {
                  by += (laneIdx - 1) * 20;
                }
                occupiedBoxes.push({ x: bx, y: by });

                return (
                  <g key={lane.lane_id}>
                    <circle cx={hx} cy={hy} r={heatRadius} fill="url(#opHeatGrad)" />
                    <line
                      x1={hx}
                      y1={hy}
                      x2={tx}
                      y2={ty}
                      stroke="#ff4655"
                      strokeWidth={2.3}
                      strokeDasharray="6,4"
                      opacity={0.9}
                    />
                    <circle cx={hx} cy={hy} r={5.5} fill="#ff4655" stroke="#ffffff" strokeWidth={1.5} />
                    <rect
                      x={bx - 29}
                      y={by - 8}
                      width={58}
                      height={16}
                      rx={4}
                      fill="#3b0a12"
                      fillOpacity={0.94}
                      stroke="#ff4655"
                      strokeWidth={1.1}
                    />
                    <text
                      x={bx}
                      y={by + 3.5}
                      textAnchor="middle"
                      fill="#ffd5d8"
                      fontSize={9.5}
                      fontWeight={800}
                    >
                      OP {lane.share_pct.toFixed(0)}%
                    </text>
                  </g>
                );
              });
            })()}

          {/* Inferred Utility Cast Origins -> Cones -> 68%/90% Confidence Zones */}
          {showUtilityCones &&
            [...visibleCasts, ...(sandboxCast ? [sandboxCast] : [])].map((ev) => {
              const color = CAT_COLORS[ev.ability_category] ?? '#00aeef';
              const isSelected = inspectedCast?.event_id === ev.event_id;
              const ox = ev.cast_origin.x * SCALE;
              const oy = ev.cast_origin.y * SCALE;
              const lx = ev.inferred_center.x * SCALE;
              const ly = ev.inferred_center.y * SCALE;
              const conePoints = buildConePolygon(
                ev.cast_origin.x,
                ev.cast_origin.y,
                ev.cone_angle_deg,
                ev.cone_spread_deg,
                ev.cone_length,
              );

              return (
                <g
                  key={ev.event_id}
                  style={{ cursor: 'pointer' }}
                  onClick={(clickEvt) => {
                    if (sandboxMode) return;
                    clickEvt.stopPropagation();
                    setSelectedEventId(ev.event_id);
                  }}
                >
                  <polygon
                    points={conePoints}
                    fill={color}
                    fillOpacity={isSelected ? 0.24 : 0.09}
                    stroke={color}
                    strokeOpacity={isSelected ? 0.65 : 0.22}
                    strokeWidth={1}
                  />
                  <line
                    x1={ox}
                    y1={oy}
                    x2={lx}
                    y2={ly}
                    stroke={color}
                    strokeWidth={isSelected ? 2.2 : 1.1}
                    strokeOpacity={isSelected ? 0.95 : 0.55}
                  />
                  {/* 90% Outer Confidence Band */}
                  {isSelected && (
                    <circle
                      cx={lx}
                      cy={ly}
                      r={ev.radius_90 * SCALE * 0.55}
                      fill="none"
                      stroke={color}
                      strokeWidth={1.3}
                      strokeDasharray="4,3"
                      opacity={0.85}
                    />
                  )}
                  {/* 68% Core Inferred Landing Zone */}
                  <circle
                    cx={lx}
                    cy={ly}
                    r={ev.radius_68 * SCALE * 0.52}
                    fill={color}
                    fillOpacity={isSelected ? 0.36 : 0.17}
                    stroke={color}
                    strokeWidth={isSelected ? 2.2 : 1.2}
                  />
                  {/* Cast Origin Marker */}
                  <circle
                    cx={ox}
                    cy={oy}
                    r={isSelected ? 5.2 : 3.6}
                    fill="#091220"
                    stroke={color}
                    strokeWidth={2}
                  />
                </g>
              );
            })}
        </svg>
      </div>

      {/* Legend & Bayesian Spatial Inference Inspector */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          gap: 8,
          marginTop: 9,
          fontSize: '0.73rem',
          color: '#94a3b8',
        }}
      >
        <span>
          <strong style={{ color: '#00aeef' }}>● Smoke</strong> &nbsp;
          <strong style={{ color: '#f59e0b' }}>● Flash</strong> &nbsp;
          <strong style={{ color: '#a855f7' }}>● Recon</strong> &nbsp;
          <strong style={{ color: '#ff4655' }}>● Molly / Op Sightline</strong>
        </span>
        <span>Click any cast cone on map to inspect 4-factor Bayesian landing inference</span>
      </div>

      {inspectedCast && (
        <div className="inspector-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <div>
              <strong style={{ color: '#38d6ff' }}>
                [{inspectedCast.side.toUpperCase()} • R{inspectedCast.round_number} @{inspectedCast.timestamp_sec}s]
              </strong>{' '}
              <strong>
                {inspectedCast.player_name} ({inspectedCast.agent}) — {inspectedCast.ability_name}
              </strong>{' '}
              → Inferred Target: <strong style={{ color: '#10b981' }}>{inspectedCast.primary_callout}</strong>
            </div>
            <div>
              <span
                style={{
                  background: 'rgba(16, 185, 129, 0.18)',
                  color: '#34d399',
                  padding: '2px 8px',
                  borderRadius: 4,
                  fontWeight: 800,
                }}
              >
                {Math.round(inspectedCast.confidence * 100)}% CONFIDENCE ({inspectedCast.confidence_tier})
              </span>
            </div>
          </div>
          <p style={{ margin: '6px 0', color: '#cbd5e1' }}>{inspectedCast.inference_rationale}</p>
          <div className="candidate-bars">
            {inspectedCast.candidates.slice(0, 4).map((cand) => (
              <div key={cand.callout_id} className="cand-item">
                <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700 }}>
                  <span>{cand.callout_name}</span>
                  <span style={{ color: '#38d6ff' }}>{Math.round(cand.probability * 100)}%</span>
                </div>
                <div style={{ fontSize: '0.69rem', color: '#94a3b8', marginTop: 2 }}>
                  Range: {cand.physics_score.toFixed(2)} • Choke Prior: {cand.affordance_score.toFixed(2)} • 6s Engage:{' '}
                  {cand.engagement_score.toFixed(2)}x
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Top Recurring Utility Hotspots Quick List */}
      {hotspots.length > 0 && (
        <div style={{ marginTop: 11 }}>
          <div className="control-label" style={{ marginBottom: 6 }}>
            Top Recurring Utility Target Zones ({topology.map_name})
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 7 }}>
            {hotspots.slice(0, 4).map((hs, i) => (
              <div
                key={`${hs.callout_name}-${hs.ability_category}-${i}`}
                style={{
                  background: '#0a1220',
                  border: '1px solid #1c2d4a',
                  borderRadius: 6,
                  padding: '7px 9px',
                  fontSize: '0.75rem',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700 }}>
                  <span style={{ color: CAT_COLORS[hs.ability_category] }}>
                    [{hs.ability_category.toUpperCase()}] {hs.callout_name}
                  </span>
                  <span>
                    {hs.cast_count}x ({hs.share_pct}%)
                  </span>
                </div>
                <div style={{ color: '#94a3b8', fontSize: '0.71rem', marginTop: 2 }}>{hs.coach_note}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
