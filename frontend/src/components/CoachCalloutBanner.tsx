import React from 'react';
import { CoachTimeoutCard } from '../types';

interface Props {
  cards: CoachTimeoutCard[];
}

export const CoachCalloutBanner: React.FC<Props> = ({ cards }) => {
  return (
    <section aria-label="5-Second Coach Timeout Callouts" className="callout-grid">
      {cards.map((card) => (
        <article key={card.id} className={`callout-card urgency-${card.urgency}`}>
          <div>
            <div className="callout-header">
              <span className="callout-cat">{card.category}</span>
              <span className="callout-stat">
                {card.evidence_stat} (n={card.sample_size})
              </span>
            </div>
            <p className="callout-headline" style={{ marginTop: 8 }}>
              {card.headline_5s}
            </p>
          </div>
          <div>
            <div style={{ fontSize: '0.7rem', color: '#94a3b8', marginBottom: 5 }}>
              <strong>TRIGGER:</strong> {card.trigger_when}
            </div>
            <div className="callout-action">
              <strong style={{ color: '#38d6ff' }}>C9 CALL:</strong> {card.c9_counter_action}
            </div>
          </div>
        </article>
      ))}
    </section>
  );
};
