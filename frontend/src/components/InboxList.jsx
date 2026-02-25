import React from 'react';

/**
 * InboxList — Gmail-style email list.
 * Shows sender avatar, subject, preview, date.
 * Click a row → selects that email.
 */
export default function InboxList({
  emails,
  loading,
  selectedId,
  onSelect,
  onRefresh,
}) {
  /** Extract initials from sender name/email */
  const getInitials = (sender) => {
    if (!sender) return '?';
    const name = sender.split('<')[0].trim();
    if (!name) return '?';
    const parts = name.replace(/"/g, '').split(/\s+/);
    return parts.length >= 2
      ? (parts[0][0] + parts[1][0]).toUpperCase()
      : name.substring(0, 2).toUpperCase();
  };

  /** Extract display name from "Name <email>" format */
  const getDisplayName = (sender) => {
    if (!sender) return 'Unknown';
    const name = sender.split('<')[0].trim().replace(/"/g, '');
    return name || sender;
  };

  /** Format date string into compact format */
  const formatDate = (dateStr) => {
    if (!dateStr) return '';
    try {
      const d = new Date(dateStr);
      const now = new Date();
      const isToday = d.toDateString() === now.toDateString();
      if (isToday) {
        return d.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
      }
      return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    } catch {
      return '';
    }
  };

  /** Get a short body preview */
  const getPreview = (body) => {
    if (!body) return 'No content';
    const clean = body.replace(/\s+/g, ' ').trim();
    return clean.length > 90 ? clean.substring(0, 90) + '…' : clean;
  };

  /** Generate a consistent colour for the avatar based on sender */
  const getAvatarColor = (sender) => {
    const colors = [
      '#6366f1', '#8b5cf6', '#ec4899', '#f43f5e',
      '#f97316', '#eab308', '#22c55e', '#14b8a6',
      '#06b6d4', '#3b82f6',
    ];
    let hash = 0;
    for (let i = 0; i < (sender || '').length; i++) {
      hash = sender.charCodeAt(i) + ((hash << 5) - hash);
    }
    return colors[Math.abs(hash) % colors.length];
  };

  if (loading) {
    return (
      <div className="inbox-loading">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="inbox-skeleton">
            <div className="skeleton-avatar pulse" />
            <div className="skeleton-content">
              <div className="skeleton-line skeleton-line-short pulse" />
              <div className="skeleton-line pulse" />
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (emails.length === 0) {
    return (
      <div className="card">
        <div className="empty-state">
          <div className="empty-icon">📭</div>
          <p>No emails found in your inbox.</p>
          <button className="btn btn-outline" onClick={onRefresh} style={{ marginTop: 16 }}>
            ↻ Refresh Inbox
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="inbox-container fade-in">
      <div className="inbox-header">
        <h3 className="inbox-title">
          <span className="icon">📥</span> Inbox
          <span className="inbox-count">{emails.length}</span>
        </h3>
        <button className="btn btn-sm btn-outline" onClick={onRefresh}>
          ↻ Refresh
        </button>
      </div>

      <div className="inbox-list">
        {emails.map((email) => (
          <div
            key={email.id}
            className={`inbox-row ${selectedId === email.id ? 'selected' : ''} ${!email.is_read ? 'unread' : ''}`}
            onClick={() => onSelect(email)}
          >
            <div
              className="inbox-avatar"
              style={{ background: getAvatarColor(email.sender) }}
            >
              {getInitials(email.sender)}
            </div>

            <div className="inbox-content">
              <div className="inbox-top-row">
                <span className="inbox-sender">{getDisplayName(email.sender)}</span>
                <span className="inbox-date">{formatDate(email.date)}</span>
              </div>
              <div className="inbox-subject">{email.subject || '(no subject)'}</div>
              <div className="inbox-preview">{getPreview(email.body)}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
