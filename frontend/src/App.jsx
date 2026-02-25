import React, { useState, useEffect, useCallback } from 'react';
import Header from './components/Header';
import InboxList from './components/InboxList';
import EmailDetail from './components/EmailDetail';
import EmailHistory from './components/EmailHistory';
import './App.css';

const API_BASE = '/api';

export default function App() {
  // ── Tab state ────────────────────────────────────────
  const [activeTab, setActiveTab] = useState('inbox');

  // ── Inbox state ──────────────────────────────────────
  const [emails, setEmails] = useState([]);
  const [inboxLoading, setInboxLoading] = useState(true);
  const [selectedEmail, setSelectedEmail] = useState(null);

  // ── Fetch inbox from Gmail ───────────────────────────
  const fetchInbox = useCallback(async () => {
    setInboxLoading(true);
    try {
      const res = await fetch(`${API_BASE}/inbox?limit=20`);
      if (!res.ok) throw new Error('Failed to fetch inbox');
      const data = await res.json();
      setEmails(data.emails || []);
    } catch (err) {
      console.error('Inbox fetch error:', err);
      setEmails([]);
    } finally {
      setInboxLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchInbox();
  }, [fetchInbox]);

  // ── Handlers ─────────────────────────────────────────
  const handleSelectEmail = (email) => {
    setSelectedEmail(email);
  };

  const handleBackToInbox = () => {
    setSelectedEmail(null);
    // Refresh inbox when returning
    fetchInbox();
  };

  return (
    <div className="app-container">
      <Header />

      {/* Tab Navigation */}
      <div className="tab-nav">
        <button
          className={`tab-btn ${activeTab === 'inbox' ? 'active' : ''}`}
          onClick={() => { setActiveTab('inbox'); setSelectedEmail(null); }}
        >
          📥 Inbox
        </button>
        <button
          className={`tab-btn ${activeTab === 'history' ? 'active' : ''}`}
          onClick={() => setActiveTab('history')}
        >
          📋 Sent / History
        </button>
      </div>

      {activeTab === 'inbox' ? (
        <div className="fade-in">
          {selectedEmail ? (
            <EmailDetail
              email={selectedEmail}
              onBack={handleBackToInbox}
            />
          ) : (
            <InboxList
              emails={emails}
              loading={inboxLoading}
              selectedId={null}
              onSelect={handleSelectEmail}
              onRefresh={fetchInbox}
            />
          )}
        </div>
      ) : (
        <EmailHistory />
      )}
    </div>
  );
}
