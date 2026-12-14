import React, { useEffect, useState } from 'react';
import { predictEconomyBuy } from '../api';
import {
  EconomyBuyPredictionResponse,
  MapName,
  OperatorTriggerProfile,
  Side,
} from '../types';

interface Props {
  teamId: string;
  mapName: MapName;
  opProfile: OperatorTriggerProfile;
  initialPrediction: EconomyBuyPredictionResponse;
}

export const EconomyOpPredictor: React.FC<Props> = ({
  teamId,
  mapName,
  opProfile,
  initialPrediction,
}) => {
  const [roundNumber, setRoundNumber] = useState(6);
  const [side, setSide] = useState<Side>('Defense');
  const [playerBank, setPlayerBank] = useState(5150);
  const [teamBank, setTeamBank] = useState(4450);
  const [postTimeout, setPostTimeout] = useState(false);
  const [prediction, setPrediction] = useState<EconomyBuyPredictionResponse>(initialPrediction);

  useEffect(() => {
    setPrediction(initialPrediction);
  }, [initialPrediction]);

  const runPredict = async (overrides?: {
    round?: number;
    side?: Side;
    pBank?: number;
    tBank?: number;
    timeout?: boolean;
  }) => {
    const nextRound = overrides?.round ?? roundNumber;
    const nextSide = overrides?.side ?? side;
    const isPistolReset = nextRound === 1 || nextRound === 13;
    const wasPistolReset = roundNumber === 1 || roundNumber === 13;
    const nextPBank = isPistolReset
      ? 800
      : overrides?.pBank ?? (wasPistolReset && playerBank === 800 ? 4800 : playerBank);
    const nextTBank = isPistolReset
      ? 800
      : overrides?.tBank ?? (wasPistolReset && teamBank === 800 ? 4300 : teamBank);
    const nextTimeout = overrides?.timeout ?? postTimeout;

    setRoundNumber(nextRound);
    setSide(nextSide);
    setPlayerBank(nextPBank);
    setTeamBank(nextTBank);
    setPostTimeout(nextTimeout);

    try {
      const res = await predictEconomyBuy({
        team_id: teamId,
        map_name: mapName,
        round_number: nextRound,
        side: nextSide,
        primary_player_bank: nextPBank,
        team_avg_bank: nextTBank,
        loss_streak: nextPBank < 3600 ? 1 : 0,
        post_timeout: nextTimeout,
      });
      setPrediction(res);
    } catch {
      // retain previous valid prediction
    }
  };

  const bannerClass =
    prediction.threat_banner === 'CRITICAL OPERATOR THREAT'
      ? 'critical'
      : prediction.threat_banner === 'OUTLAW ANTI-ECO TRAP'
        ? 'warn'
        : '';

  return (
    <div>
      <div className="toolbar-row" style={{ marginBottom: 10 }}>
        <span className="control-label">1-Click Timeout Presets:</span>
        <button
          type="button"
          className="chip-btn op-active"
          onClick={() => runPredict({ round: 6, side: 'Defense', pBank: 5250, tBank: 4600, timeout: true })}
        >
          R6 Rich Op (5250)
        </button>
        <button
          type="button"
          className="chip-btn"
          onClick={() => runPredict({ round: 3, side: 'Defense', pBank: 3400, tBank: 3150, timeout: false })}
        >
          R3 Outlaw Trap (3400)
        </button>
        <button
          type="button"
          className="chip-btn"
          onClick={() => runPredict({ round: 5, side: 'Defense', pBank: 2000, tBank: 1950, timeout: false })}
        >
          Low-Econ Eco (2000)
        </button>
      </div>

      <div className={`threat-banner ${bannerClass}`}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <strong style={{ fontSize: '0.84rem', letterSpacing: '0.04em' }}>
            {prediction.threat_banner}
          </strong>
          <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#38d6ff' }}>
            {prediction.primary_player} ({prediction.primary_agent})
          </span>
        </div>
        <p style={{ margin: '6px 0 0', fontSize: '0.83rem', fontWeight: 700 }}>
          {prediction.coach_5s_callout}
        </p>
      </div>

      <div className="slider-grid">
        <div className="slider-box">
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', fontWeight: 700 }}>
            <span>{opProfile.primary_operator_player} Bank</span>
            <span style={{ color: '#38d6ff' }}>{playerBank} creds</span>
          </div>
          <input
            aria-label="Primary Sniper Bank"
            type="range"
            min={800}
            max={9000}
            step={100}
            value={playerBank}
            onChange={(e) => runPredict({ pBank: Number(e.target.value) })}
          />
        </div>

        <div className="slider-box">
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', fontWeight: 700 }}>
            <span>Team Avg Bank</span>
            <span style={{ color: '#38d6ff' }}>{teamBank} creds</span>
          </div>
          <input
            aria-label="Team Average Bank"
            type="range"
            min={800}
            max={9000}
            step={100}
            value={teamBank}
            onChange={(e) => runPredict({ tBank: Number(e.target.value) })}
          />
        </div>

        <div className="slider-box">
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', fontWeight: 700 }}>
            <span>Round Number</span>
            <span>Round {roundNumber}</span>
          </div>
          <input
            aria-label="Round Number"
            type="range"
            min={1}
            max={24}
            step={1}
            value={roundNumber}
            onChange={(e) => runPredict({ round: Number(e.target.value) })}
          />
        </div>

        <div className="slider-box" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <button
            type="button"
            className={`chip-btn ${side === 'Defense' ? 'active' : ''}`}
            onClick={() => runPredict({ side: side === 'Defense' ? 'Attack' : 'Defense' })}
          >
            Side: {side}
          </button>
          <button
            type="button"
            className={`chip-btn ${postTimeout ? 'op-active' : ''}`}
            onClick={() => runPredict({ timeout: !postTimeout })}
          >
            {postTimeout ? 'Post-Timeout: YES' : 'Post-Timeout: NO'}
          </button>
        </div>
      </div>

      <div style={{ marginBottom: 12 }}>
        <div className="control-label" style={{ marginBottom: 7 }}>
          Predicted Weapon Purchase Distribution
        </div>
        {Object.entries(prediction.weapon_probabilities).map(([weapon, prob]) => {
          const pct = Math.round(prob * 100);
          const barColor =
            weapon === 'Operator'
              ? '#ff4655'
              : weapon === 'Outlaw'
                ? '#f59e0b'
                : weapon === 'Vandal/Phantom'
                  ? '#00aeef'
                  : '#64748b';
          return (
            <div key={weapon} className="prob-row">
              <div className="prob-label-line">
                <span>{weapon}</span>
                <span>{pct}%</span>
              </div>
              <div className="prob-track">
                <div className="prob-fill" style={{ width: `${pct}%`, background: barColor }} />
              </div>
            </div>
          );
        })}
      </div>

      <div
        style={{
          background: '#0a1220',
          border: '1px solid #1e3150',
          borderRadius: 8,
          padding: '10px 12px',
        }}
      >
        <div className="control-label">
          Primary Opening Hold Lane ({prediction.predicted_hold_lane}) — C9 Counter Protocol
        </div>
        <ul className="protocol-list">
          {prediction.counter_utility_steps.map((step, idx) => (
            <li key={idx}>{step}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};
