import React, { useState, useEffect } from 'react';

/**
 * ReplyEditor — Editable reply draft with approve / regenerate / feedback controls.
 */
export default function ReplyEditor({
  reply,
  step,
  loading,
  onApprove,
  onRegenerate,
  onFeedback,
  feedback,
  tone,
}) {
  const [editedReply, setEditedReply] = useState('');

  // Sync the textarea whenever a new reply comes in
  useEffect(() => {
    if (reply?.full_reply) {
      setEditedReply(reply.full_reply);
    }
  }, [reply]);

  const isApproved = step === 'approved';

  return (
    <div className="card fade-in" style={{ marginBottom: 20 }}>
      <div className="card-header">
        <h3 className="card-title">
          <span className="icon">{isApproved ? '✅' : '✍️'}</span>
          {isApproved ? 'Approved Reply' : 'Draft Reply'}
        </h3>
        {reply?.generator && (
          <span
            className="badge"
            style={{
              fontSize: '0.7rem',
              background: reply.generator === 'llm' ? 'var(--info-bg)' : 'var(--warning-bg)',
              color: reply.generator === 'llm' ? 'var(--info)' : 'var(--warning)',
              border: `1px solid ${reply.generator === 'llm' ? 'rgba(59,130,246,0.2)' : 'rgba(245,158,11,0.2)'}`,
            }}
          >
            {reply.generator === 'llm' ? '🤖 AI Generated' : '📄 Template'}
          </span>
        )}
      </div>

      {/* Success banner */}
      {isApproved && (
        <div className="alert alert-success">
          ✅ Reply approved successfully! Ready to send.
        </div>
      )}

      {/* Suggested subject */}
      {reply?.suggested_subject && (
        <div className="form-group">
          <label>Suggested subject line</label>
          <input
            type="text"
            value={reply.suggested_subject}
            readOnly
            style={{ background: 'var(--bg-glass)' }}
          />
        </div>
      )}

      {/* Editable reply body */}
      <div className="form-group">
        <label>Reply body {!isApproved && '(editable)'}</label>
        <textarea
          value={editedReply}
          onChange={(e) => setEditedReply(e.target.value)}
          disabled={isApproved}
          rows={10}
          style={{
            minHeight: 200,
            background: isApproved ? 'var(--bg-glass)' : undefined,
          }}
        />
      </div>

      {/* Action buttons */}
      {!isApproved && (
        <div className="btn-group">
          <button
            className="btn btn-success"
            onClick={() => onApprove(editedReply)}
            disabled={loading || !editedReply.trim()}
          >
            {loading ? <span className="spinner" /> : '✅'} Approve & Send
          </button>

          <button
            className="btn btn-outline"
            onClick={() => onRegenerate(tone)}
            disabled={loading}
          >
            🔄 Regenerate
          </button>

          {/* Quick tone switches */}
          {['formal', 'friendly', 'concise'].filter(t => t !== tone).map(t => (
            <button
              key={t}
              className="btn btn-sm btn-outline"
              onClick={() => onRegenerate(t)}
              disabled={loading}
            >
              Try {t}
            </button>
          ))}
        </div>
      )}

      {/* Feedback buttons (visible after approval) */}
      {isApproved && (
        <div className="feedback-group">
          <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', alignSelf: 'center' }}>
            Rate this reply:
          </span>
          <button
            className={`feedback-btn ${feedback === 'thumbs_up' ? 'active-up' : ''}`}
            onClick={() => onFeedback('thumbs_up')}
          >
            👍
          </button>
          <button
            className={`feedback-btn ${feedback === 'thumbs_down' ? 'active-down' : ''}`}
            onClick={() => onFeedback('thumbs_down')}
          >
            👎
          </button>
          {feedback && (
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', alignSelf: 'center' }}>
              Feedback recorded — thank you!
            </span>
          )}
        </div>
      )}
    </div>
  );
}
