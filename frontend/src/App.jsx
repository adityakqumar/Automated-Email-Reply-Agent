import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import EmailInput from './components/EmailInput';
import ClassificationResult from './components/ClassificationResult';
import ReplyEditor from './components/ReplyEditor';
import EmailHistory from './components/EmailHistory';
import './App.css';

/**
 * API base — in dev, Vite proxies /api to localhost:8000.
 * In production, set this to the actual backend URL.
 */
const API_BASE = '/api';

export default function App() {
  // ── Tab state ────────────────────────────────────────
  const [activeTab, setActiveTab] = useState('compose');

  // ── Pipeline state ───────────────────────────────────
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [step, setStep] = useState('input'); // input → classified → reply → approved

  // ── Data flowing through the pipeline ────────────────
  const [emailText, setEmailText] = useState('');
  const [tone, setTone] = useState('formal');
  const [classification, setClassification] = useState(null);
  const [parsed, setParsed] = useState(null);
  const [reply, setReply] = useState(null);
  const [logId, setLogId] = useState(null);
  const [feedback, setFeedback] = useState('');

  // ── Test email samples ───────────────────────────────
  const [testEmails, setTestEmails] = useState([]);

  useEffect(() => {
    fetch(`${API_BASE}/test-emails`)
      .then(res => res.json())
      .then(data => setTestEmails(data.emails || []))
      .catch(() => {}); // silently fail if backend isn't running
  }, []);

  // ── Handlers ─────────────────────────────────────────

  /** Full pipeline: classify → generate in one call */
  const handleProcess = async () => {
    if (!emailText.trim()) return;
    setLoading(true);
    setError('');
    setStep('input');
    setClassification(null);
    setReply(null);
    setFeedback('');

    try {
      const res = await fetch(`${API_BASE}/process`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email_text: emailText, tone }),
      });

      if (!res.ok) throw new Error(`Server error: ${res.status}`);
      const data = await res.json();

      setParsed(data.parsed);
      setClassification(data.classification);
      setReply(data.reply);
      setLogId(data.log_id);
      setStep('reply');
    } catch (err) {
      setError(err.message || 'Failed to process email.');
    } finally {
      setLoading(false);
    }
  };

  /** Approve the reply (optionally edited) */
  const handleApprove = async (editedReply) => {
    setLoading(true);
    setError('');

    try {
      const res = await fetch(`${API_BASE}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ log_id: logId, approved_reply: editedReply }),
      });

      if (!res.ok) throw new Error(`Approve failed: ${res.status}`);
      setStep('approved');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  /** Regenerate reply with a different tone */
  const handleRegenerate = async (newTone) => {
    setLoading(true);
    setError('');

    try {
      const res = await fetch(`${API_BASE}/regenerate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ log_id: logId, tone: newTone || tone }),
      });

      if (!res.ok) throw new Error(`Regenerate failed: ${res.status}`);
      const data = await res.json();
      setReply(data.reply);
      setTone(newTone || tone);
      setStep('reply');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  /** Submit feedback */
  const handleFeedback = async (type) => {
    try {
      await fetch(`${API_BASE}/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ log_id: logId, feedback: type }),
      });
      setFeedback(type);
    } catch {
      // silent fail for feedback
    }
  };

  /** Reset the pipeline for a new email */
  const handleReset = () => {
    setEmailText('');
    setStep('input');
    setClassification(null);
    setReply(null);
    setParsed(null);
    setLogId(null);
    setFeedback('');
    setError('');
  };

  // ── Derived state for pipeline step indicators ───────
  const pipelineSteps = [
    { key: 'input',      label: 'Email Input',     number: '01', active: step === 'input', done: ['classified','reply','approved'].includes(step) },
    { key: 'classified', label: 'Classification',  number: '02', active: step === 'classified', done: ['reply','approved'].includes(step) },
    { key: 'reply',      label: 'Reply & Approve', number: '03', active: step === 'reply', done: step === 'approved' },
  ];

  return (
    <div className="app-container">
      <Header />

      {/* Tab Navigation */}
      <div className="tab-nav">
        <button
          className={`tab-btn ${activeTab === 'compose' ? 'active' : ''}`}
          onClick={() => setActiveTab('compose')}
        >
          ✉️ Compose
        </button>
        <button
          className={`tab-btn ${activeTab === 'history' ? 'active' : ''}`}
          onClick={() => setActiveTab('history')}
        >
          📋 History
        </button>
      </div>

      {activeTab === 'compose' ? (
        <div className="fade-in">
          {/* Pipeline Progress Steps */}
          <div className="pipeline-steps">
            {pipelineSteps.map((s) => (
              <div key={s.key} className={`pipeline-step ${s.active ? 'active' : ''} ${s.done ? 'done' : ''}`}>
                <div className="step-number">{s.done ? '✓' : s.number}</div>
                <div className="step-label">{s.label}</div>
              </div>
            ))}
          </div>

          {/* Error Alert */}
          {error && (
            <div className="alert alert-danger">
              ⚠️ {error}
              <button className="btn btn-sm btn-outline" style={{ marginLeft: 'auto' }} onClick={() => setError('')}>
                Dismiss
              </button>
            </div>
          )}

          {/* Step 1: Email Input */}
          <EmailInput
            emailText={emailText}
            setEmailText={setEmailText}
            tone={tone}
            setTone={setTone}
            onProcess={handleProcess}
            loading={loading}
            disabled={step !== 'input'}
            testEmails={testEmails}
            onReset={handleReset}
            step={step}
          />

          {/* Step 2: Classification Result */}
          {classification && (
            <ClassificationResult
              classification={classification}
              parsed={parsed}
            />
          )}

          {/* Step 3: Reply Editor */}
          {reply && (
            <ReplyEditor
              reply={reply}
              step={step}
              loading={loading}
              onApprove={handleApprove}
              onRegenerate={handleRegenerate}
              onFeedback={handleFeedback}
              feedback={feedback}
              tone={tone}
            />
          )}
        </div>
      ) : (
        <EmailHistory />
      )}
    </div>
  );
}
