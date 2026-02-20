import React, { useState, useEffect } from 'react';

const API_BASE = '/api';

const intentLabels = {
  job_inquiry: '💼 Job',
  meeting_request: '📅 Meeting',
  support_request: '🛠️ Support',
  sales: '💰 Sales',
  spam: '🚫 Spam',
  other: '📌 Other',
};

/**
 * EmailHistory — Table of past processed emails with expandable detail panels.
 */
export default function EmailHistory() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    fetchLogs();
  }, []);

  const fetchLogs = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/history?limit=50`);
      if (!res.ok) throw new Error('Failed to fetch');
      const data = await res.json();
      setLogs(data.logs || []);
    } catch {
      setLogs([]);
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (iso) => {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const toggleExpand = (id) => {
    setExpandedId(expandedId === id ? null : id);
  };

  if (loading) {
    return (
      <div className="loading-overlay">
        <div className="spinner" />
        <span>Loading email history…</span>
      </div>
    );
  }

  if (logs.length === 0) {
    return (
      <div className="card">
        <div className="empty-state">
          <div className="empty-icon">📭</div>
          <p>No emails processed yet.</p>
          <p style={{ fontSize: '0.82rem', marginTop: 8, color: 'var(--text-muted)' }}>
            Switch to the Compose tab to process your first email.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="card fade-in">
      <div className="card-header">
        <h3 className="card-title">
          <span className="icon">📋</span> Email History
        </h3>
        <button className="btn btn-sm btn-outline" onClick={fetchLogs}>
          ↻ Refresh
        </button>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table className="history-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Subject</th>
              <th>Intent</th>
              <th>Confidence</th>
              <th>Status</th>
              <th>Feedback</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((log) => (
              <React.Fragment key={log.id}>
                <tr onClick={() => toggleExpand(log.id)}>
                  <td>{formatDate(log.created_at)}</td>
                  <td>{log.subject || '(no subject)'}</td>
                  <td>
                    <span className={`badge badge-${log.intent}`}>
                      {intentLabels[log.intent] || log.intent}
                    </span>
                  </td>
                  <td>{Math.round((log.confidence || 0) * 100)}%</td>
                  <td>
                    <span className={`badge badge-${log.status === 'approved' ? 'approved' : 'draft'}`}>
                      {log.status}
                    </span>
                  </td>
                  <td>{log.feedback === 'thumbs_up' ? '👍' : log.feedback === 'thumbs_down' ? '👎' : '—'}</td>
                </tr>

                {/* Expanded detail panel */}
                {expandedId === log.id && (
                  <tr>
                    <td colSpan={6} style={{ padding: 0, border: 'none' }}>
                      <div className="detail-panel">
                        <div className="detail-row">
                          <span className="detail-label">From</span>
                          <span className="detail-value">{log.sender || '—'}</span>
                        </div>
                        <div className="detail-row">
                          <span className="detail-label">Original Email</span>
                          <span className="detail-value">{log.original_email}</span>
                        </div>
                        <div className="detail-row">
                          <span className="detail-label">Reasoning</span>
                          <span className="detail-value">{log.classification_reasoning || '—'}</span>
                        </div>
                        <div className="detail-row">
                          <span className="detail-label">Generated Reply</span>
                          <span className="detail-value">{log.generated_reply || '—'}</span>
                        </div>
                        {log.approved_reply && (
                          <div className="detail-row">
                            <span className="detail-label">Approved Reply</span>
                            <span className="detail-value">{log.approved_reply}</span>
                          </div>
                        )}
                        <div className="detail-row">
                          <span className="detail-label">Tone</span>
                          <span className="detail-value">{log.tone}</span>
                        </div>
                        {log.suggested_subject && (
                          <div className="detail-row">
                            <span className="detail-label">Suggested Subject</span>
                            <span className="detail-value">{log.suggested_subject}</span>
                          </div>
                        )}
                      </div>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
