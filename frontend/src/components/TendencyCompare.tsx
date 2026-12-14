import React, { useEffect, useState } from 'react';
import { compareTendencies } from '../api';
import { MapName, TendencyComparisonResponse } from '../types';

interface Props {
  primaryTeamId: string;
  mapName: MapName;
  availableTeams: Array<Record<string, string>>;
  initialComparison: TendencyComparisonResponse;
}

export const TendencyCompare: React.FC<Props> = ({
  primaryTeamId,
  mapName,
  availableTeams,
  initialComparison,
}) => {
  const [refTeamId, setRefTeamId] = useState('C9');
  const [comparison, setComparison] = useState<TendencyComparisonResponse>(initialComparison);

  useEffect(() => {
    setComparison(initialComparison);
    setRefTeamId(initialComparison.reference_team.team_id);
  }, [initialComparison]);

  const handleRefChange = async (nextRef: string) => {
    setRefTeamId(nextRef);
    try {
      const res = await compareTendencies(primaryTeamId, nextRef, mapName);
      setComparison(res);
    } catch {
      // retain previous comparison
    }
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
        <span className="control-label">Compare {comparison.primary_team.team_id} Against:</span>
        <select
          aria-label="Reference Team Selector"
          className="tactical-select"
          style={{ padding: '5px 9px', fontSize: '0.78rem' }}
          value={refTeamId}
          onChange={(e) => handleRefChange(e.target.value)}
        >
          {availableTeams
            .filter((t) => t.team_id !== primaryTeamId)
            .map((t) => (
              <option key={t.team_id} value={t.team_id}>
                {t.team_name}
              </option>
            ))}
        </select>
      </div>

      <div className="threat-banner">
        <strong style={{ fontSize: '0.8rem', color: '#38d6ff' }}>5-SECOND HEAD-TO-HEAD GAMEPLAN</strong>
        <p style={{ margin: '5px 0 0', fontSize: '0.81rem', fontWeight: 700 }}>
          {comparison.matchup_gameplan_5s}
        </p>
      </div>

      <div style={{ marginBottom: 12 }}>
        {comparison.deltas.map((item) => (
          <div key={item.metric_label} style={{ marginBottom: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', fontWeight: 700 }}>
              <span>{item.metric_label}</span>
              <span>
                <span style={{ color: '#ff7a85' }}>
                  {comparison.primary_team.team_id} {item.primary_value.toFixed(0)}
                </span>{' '}
                vs{' '}
                <span style={{ color: '#38d6ff' }}>
                  {comparison.reference_team.team_id} {item.reference_value.toFixed(0)}
                </span>
              </span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 5, marginTop: 3 }}>
              <div className="prob-track">
                <div
                  className="prob-fill"
                  style={{ width: `${item.primary_value}%`, background: '#ff4655' }}
                />
              </div>
              <div className="prob-track">
                <div
                  className="prob-fill"
                  style={{ width: `${item.reference_value}%`, background: '#00aeef' }}
                />
              </div>
            </div>
          </div>
        ))}
      </div>

      <div style={{ background: '#0a1220', border: '1px solid #1e3150', borderRadius: 8, padding: '10px 12px' }}>
        <div className="control-label">Exploitable Opponent Habits ({mapName})</div>
        <ul className="protocol-list">
          {comparison.exploitable_gaps.map((gap, idx) => (
            <li key={idx}>{gap}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};
