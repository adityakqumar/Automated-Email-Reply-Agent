import React from 'react';

/**
 * ClassificationResult — Displays the intent badge, confidence bar,
 * classifier type, reasoning, and spam warning.
 */
export default function ClassificationResult({ classification, parsed }) {
  if (!classification) return null;

  const { intent, confidence, reasoning, classifier } = classification;
  const pct = Math.round(confidence * 100);

  // Colour for confidence bar based on value
  const barColor =
    confidence >= 0.8
      ? 'var(--success)'
      : confidence >= 0.5
        ? 'var(--warning)'
        : 'var(--danger)';

  const intentLabels = {
    job_inquiry: '💼 Job Inquiry',
    meeting_request: '📅 Meeting Request',
    support_request: '🛠️ Support Request',
    sales: '💰 Sales',
    spam: '🚫 Spam',
    other: '📌 Other',
  };

  return (
    <div className="card fade-in" style={{ marginBottom: 20 }}>
      <div className="card-header">
        <h3 className="card-title">
          <span className="icon">🎯</span> Classification Result
        </h3>
        <span
          className="badge"
          style={{
            fontSize: '0.7rem',
            background: classifier === 'llm' ? 'var(--info-bg)' : 'var(--warning-bg)',
            color: classifier === 'llm' ? 'var(--info)' : 'var(--warning)',
            border: `1px solid ${classifier === 'llm' ? 'rgba(59,130,246,0.2)' : 'rgba(245,158,11,0.2)'}`,
          }}
        >
          {classifier === 'llm' ? '🤖 LLM' : '📐 Rule-based'}
        </span>
      </div>

      {/* Spam alert */}
      {parsed?.is_spam_rule && (
        <div className="alert alert-danger">
          🚨 <strong>Spam detected</strong> — Rule-based filter flagged {parsed.spam_keywords_matched?.length || 0} suspicious keyword(s):
          {parsed.spam_keywords_matched?.length > 0 && (
            <em style={{ marginLeft: 6 }}>
              {parsed.spam_keywords_matched.join(', ')}
            </em>
          )}
        </div>
      )}

      {/* Intent Badge */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 16 }}>
        <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', fontWeight: 500 }}>
          Detected Intent:
        </div>
        <span className={`badge badge-${intent}`}>
          {intentLabels[intent] || intent}
        </span>
      </div>

      {/* Confidence Bar */}
      <div style={{ marginBottom: 16 }}>
        <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: 4 }}>
          Confidence
        </div>
        <div className="confidence-bar-wrapper">
          <div className="confidence-bar">
            <div
              className="confidence-bar-fill"
              style={{ width: `${pct}%`, background: barColor }}
            />
          </div>
          <span className="confidence-value" style={{ color: barColor }}>
            {pct}%
          </span>
        </div>
      </div>

      {/* Reasoning */}
      {reasoning && (
        <div style={{ marginBottom: 8 }}>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: 4 }}>
            Reasoning
          </div>
          <p style={{ fontSize: '0.88rem', color: 'var(--text-primary)', lineHeight: 1.6 }}>
            {reasoning}
          </p>
        </div>
      )}

      {/* Parsed sender/subject */}
      {parsed && (parsed.sender || parsed.subject) && (
        <div style={{ marginTop: 12, display: 'flex', gap: 20, flexWrap: 'wrap' }}>
          {parsed.sender && (
            <div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                From
              </span>
              <div style={{ fontSize: '0.85rem' }}>{parsed.sender}</div>
            </div>
          )}
          {parsed.subject && (
            <div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Subject
              </span>
              <div style={{ fontSize: '0.85rem' }}>{parsed.subject}</div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
