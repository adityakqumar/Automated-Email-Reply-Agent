import React from 'react';

/**
 * Header — Branding bar at the top of the app.
 */
export default function Header() {
  return (
    <header className="header">
      <div className="header-left">
        <div className="header-logo">✉️</div>
        <div>
          <h1>AI Email Reply Agent</h1>
          <p className="header-subtitle">Classify • Generate • Approve — powered by LLM</p>
        </div>
      </div>
      <div className="badge badge-other" style={{ fontSize: '0.72rem' }}>v1.0</div>
    </header>
  );
}
