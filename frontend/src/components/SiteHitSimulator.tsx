import React, { useEffect, useState } from 'react';
import { predictSiteHit } from '../api';
import { BuyTier, MapName, SiteHitPredictionResponse } from '../types';

interface Props {
  teamId: string;
  mapName: MapName;
  availableCues: string[];
  initialPrediction: SiteHitPredictionResponse;
}

export const SiteHitSimulator: React.FC<Props> = ({
  teamId,
  mapName,
  availableCues,
  initialPrediction,
}) => {
  const [buyTier, setBuyTier] = useState<BuyTier>('rifle');
  const [selectedCues, setSelectedCues] = useState<string[]>([]);
  const [prediction, setPrediction] = useState<SiteHitPredictionResponse>(initialPrediction);

  useEffect(() => {
    setSelectedCues([]);
    setPrediction(initialPrediction);
  }, [initialPrediction, mapName, teamId]);

  const updatePrediction = async (nextTier: BuyTier, nextCues: string[]) => {
    setBuyTier(nextTier);
    setSelectedCues(nextCues);
    try {
      const res = await predictSiteHit({
        team_id: teamId,
        map_name: mapName,
        buy_tier: nextTier,
        observed_cues: nextCues,
      });
      setPrediction(res);
    } catch {
      // keep existing state
    }
  };

  const toggleCue = (cue: string) => {
    const exists = selectedCues.includes(cue);
    const next = exists ? selectedCues.filter((c) => c !== cue) : [...selectedCues, cue];
    updatePrediction(buyTier, next);
  };

  const fakePct = Math.round(prediction.fake_probability * 100);

  return (
    <div>
      <div className={`threat-banner ${fakePct >= 42 ? 'warn' : ''}`}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <strong style={{ fontSize: '0.83rem' }}>
            MOST LIKELY HIT: {prediction.most_likely_site}-SITE ({Math.round((prediction.site_probabilities[prediction.most_likely_site] ?? 0) * 100)}%)
          </strong>
          <span
            style={{
              fontSize: '0.74rem',
              fontWeight: 800,
              color: fakePct >= 42 ? '#fbbf24' : '#34d399',
            }}
          >
            FAKE ALERT: {fakePct}%
          </span>
        </div>
        <p style={{ margin: '6px 0 0', fontSize: '0.82rem', fontWeight: 700 }}>
          {prediction.coach_rotation_call}
        </p>
      </div>

      <div className="toolbar-row">
        <span className="control-label">Opponent Buy Tier:</span>
        {(['rifle', 'force', 'eco', 'operator_rig'] as BuyTier[]).map((tier) => (
          <button
            key={tier}
            type="button"
            className={`chip-btn ${buyTier === tier ? 'active' : ''}`}
            onClick={() => updatePrediction(tier, selectedCues)}
          >
            {tier.replace('_', ' ').toUpperCase()}
          </button>
        ))}
      </div>

      <div style={{ marginBottom: 12 }}>
        <div className="control-label" style={{ marginBottom: 6 }}>
          Site Execution Probabilities &amp; Timing
        </div>
        {Object.entries(prediction.site_probabilities).map(([site, prob]) => {
          const pct = Math.round(prob * 100);
          return (
            <div key={site} className="prob-row">
              <div className="prob-label-line">
                <span>{site}-Site Commit</span>
                <span>{pct}%</span>
              </div>
              <div className="prob-track">
                <div
                  className="prob-fill"
                  style={{
                    width: `${pct}%`,
                    background: site === prediction.most_likely_site ? '#00aeef' : '#475569',
                  }}
                />
              </div>
            </div>
          );
        })}
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: '#94a3b8', marginTop: 6 }}>
          <span>Expected Exec Commit: ~{prediction.expected_exec_time_sec}s</span>
          <span>Avg Defender Rotate Speed: {prediction.expected_defender_rotation_sec}s</span>
        </div>
      </div>

      <div className="control-label">
        Tap Observed Opening Utility Cues (First 20s) to Update Live Call:
      </div>
      <div className="cue-list">
        {availableCues.map((cue) => {
          const checked = selectedCues.includes(cue);
          return (
            <div
              key={cue}
              role="checkbox"
              aria-checked={checked}
              tabIndex={0}
              className={`cue-item ${checked ? 'checked' : ''}`}
              onClick={() => toggleCue(cue)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') toggleCue(cue);
              }}
            >
              <input type="checkbox" checked={checked} readOnly />
              <span>{cue}</span>
            </div>
          );
        })}
      </div>

      <div style={{ background: '#0a1220', border: '1px solid #1e3150', borderRadius: 8, padding: '9px 11px' }}>
        <div className="control-label">Tactical Tell Breakdown</div>
        <ul className="protocol-list">
          {prediction.cue_impact_notes.map((note, idx) => (
            <li key={idx}>{note}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};
