import React, { useState, useEffect } from 'react';

const API_BASE = '/api';

const intentLabels = {
    job_inquiry: '💼 Job Inquiry',
    meeting_request: '📅 Meeting Request',
    support_request: '🛠️ Support Request',
    sales: '💰 Sales',
    spam: '🚫 Spam',
    other: '📌 Other',
};

/**
 * EmailDetail — Full email view with AI reply generation.
 *
 * Flow:
 *  1. User sees full email content
 *  2. Clicks "Generate AI Reply" → calls /api/inbox/generate
 *  3. Sees classification + editable reply draft
 *  4. Clicks "Approve & Send" → calls /api/approve → sends via SMTP
 */
export default function EmailDetail({ email, onBack }) {
    const [tone, setTone] = useState('formal');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    // AI results
    const [classification, setClassification] = useState(null);
    const [reply, setReply] = useState(null);
    const [logId, setLogId] = useState(null);
    const [editedReply, setEditedReply] = useState('');
    const [step, setStep] = useState('view'); // view → generated → sent

    // Sync editor when reply changes
    useEffect(() => {
        if (reply?.full_reply) {
            setEditedReply(reply.full_reply);
        }
    }, [reply]);

    /** Generate AI reply for this email */
    const handleGenerate = async () => {
        setLoading(true);
        setError('');
        try {
            const res = await fetch(`${API_BASE}/inbox/generate`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    sender: email.sender,
                    subject: email.subject,
                    body: email.body,
                    tone,
                }),
            });

            if (!res.ok) throw new Error(`Server error: ${res.status}`);
            const data = await res.json();

            setClassification(data.classification);
            setReply(data.reply);
            setLogId(data.log_id);
            setStep('generated');
        } catch (err) {
            setError(err.message || 'Failed to generate reply.');
        } finally {
            setLoading(false);
        }
    };

    /** Approve & send the reply */
    const handleApprove = async () => {
        if (!editedReply.trim()) return;
        setLoading(true);
        setError('');
        try {
            const res = await fetch(`${API_BASE}/approve`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ log_id: logId, approved_reply: editedReply }),
            });

            if (!res.ok) throw new Error(`Approve failed: ${res.status}`);
            const data = await res.json();
            setStep('sent');
        } catch (err) {
            setError(err.message || 'Failed to send reply.');
        } finally {
            setLoading(false);
        }
    };

    /** Regenerate with different tone */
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
        } catch (err) {
            setError(err.message || 'Failed to regenerate.');
        } finally {
            setLoading(false);
        }
    };

    /** Format date */
    const formatDate = (dateStr) => {
        if (!dateStr) return '';
        try {
            const d = new Date(dateStr);
            return d.toLocaleString('en-US', {
                weekday: 'short',
                month: 'short',
                day: 'numeric',
                hour: '2-digit',
                minute: '2-digit',
            });
        } catch {
            return dateStr;
        }
    };

    const getDisplayName = (sender) => {
        if (!sender) return 'Unknown';
        return sender.split('<')[0].trim().replace(/"/g, '') || sender;
    };

    const getEmail = (sender) => {
        if (!sender) return '';
        const match = sender.match(/<(.+?)>/);
        return match ? match[1] : sender;
    };

    const confidencePct = classification ? Math.round(classification.confidence * 100) : 0;
    const barColor = classification
        ? classification.confidence >= 0.8
            ? 'var(--success)'
            : classification.confidence >= 0.5
                ? 'var(--warning)'
                : 'var(--danger)'
        : 'var(--info)';

    return (
        <div className="email-detail fade-in">
            {/* Back button */}
            <button className="btn btn-outline btn-back" onClick={onBack}>
                ← Back to Inbox
            </button>

            {/* Email header card */}
            <div className="card email-view-card">
                <div className="email-view-header">
                    <div className="email-view-meta">
                        <h2 className="email-view-subject">{email.subject || '(no subject)'}</h2>
                        <div className="email-view-info">
                            <span className="email-view-sender">
                                <strong>{getDisplayName(email.sender)}</strong>
                                <span className="email-view-email">&lt;{getEmail(email.sender)}&gt;</span>
                            </span>
                            <span className="email-view-date">{formatDate(email.date)}</span>
                        </div>
                    </div>
                </div>

                <div className="email-view-body">
                    {email.body || 'No content available.'}
                </div>
            </div>

            {/* Error */}
            {error && (
                <div className="alert alert-danger">
                    ⚠️ {error}
                    <button className="btn btn-sm btn-outline" style={{ marginLeft: 'auto' }} onClick={() => setError('')}>
                        Dismiss
                    </button>
                </div>
            )}

            {/* Generate button (only in view step) */}
            {step === 'view' && (
                <div className="generate-section card">
                    <div className="generate-controls">
                        <div className="form-group" style={{ maxWidth: 180, marginBottom: 0 }}>
                            <label htmlFor="tone-select">Reply tone</label>
                            <select
                                id="tone-select"
                                value={tone}
                                onChange={(e) => setTone(e.target.value)}
                            >
                                <option value="formal">🎩 Formal</option>
                                <option value="friendly">😊 Friendly</option>
                                <option value="concise">⚡ Concise</option>
                            </select>
                        </div>

                        <button
                            className="btn btn-primary btn-generate"
                            onClick={handleGenerate}
                            disabled={loading}
                        >
                            {loading ? (
                                <><span className="spinner" /> Generating…</>
                            ) : (
                                '🤖 Generate AI Reply'
                            )}
                        </button>
                    </div>
                </div>
            )}

            {/* Classification result */}
            {classification && (
                <div className="card fade-in" style={{ marginTop: 16 }}>
                    <div className="card-header">
                        <h3 className="card-title">
                            <span className="icon">🎯</span> Classification
                        </h3>
                        <span
                            className="badge"
                            style={{
                                fontSize: '0.7rem',
                                background: classification.classifier === 'llm' ? 'var(--info-bg)' : 'var(--warning-bg)',
                                color: classification.classifier === 'llm' ? 'var(--info)' : 'var(--warning)',
                                border: `1px solid ${classification.classifier === 'llm' ? 'rgba(59,130,246,0.2)' : 'rgba(245,158,11,0.2)'}`,
                            }}
                        >
                            {classification.classifier === 'llm' ? '🤖 LLM' : '📐 Rule-based'}
                        </span>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 16 }}>
                        <span className={`badge badge-${classification.intent}`}>
                            {intentLabels[classification.intent] || classification.intent}
                        </span>
                        <div className="confidence-bar-wrapper" style={{ flex: 1 }}>
                            <div className="confidence-bar">
                                <div
                                    className="confidence-bar-fill"
                                    style={{ width: `${confidencePct}%`, background: barColor }}
                                />
                            </div>
                            <span className="confidence-value" style={{ color: barColor }}>
                                {confidencePct}%
                            </span>
                        </div>
                    </div>

                    {classification.reasoning && (
                        <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
                            {classification.reasoning}
                        </p>
                    )}
                </div>
            )}

            {/* Reply editor */}
            {reply && (
                <div className="card fade-in" style={{ marginTop: 16 }}>
                    <div className="card-header">
                        <h3 className="card-title">
                            <span className="icon">{step === 'sent' ? '✅' : '✍️'}</span>
                            {step === 'sent' ? 'Reply Sent!' : 'Draft Reply'}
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

                    {step === 'sent' && (
                        <div className="alert alert-success">
                            ✅ Reply sent successfully to <strong>{getDisplayName(email.sender)}</strong>!
                        </div>
                    )}

                    {reply?.suggested_subject && (
                        <div className="form-group">
                            <label>Subject line</label>
                            <input
                                type="text"
                                value={reply.suggested_subject}
                                readOnly
                                style={{ background: 'var(--bg-glass)' }}
                            />
                        </div>
                    )}

                    <div className="form-group">
                        <label>Reply body {step !== 'sent' && '(editable)'}</label>
                        <textarea
                            value={editedReply}
                            onChange={(e) => setEditedReply(e.target.value)}
                            disabled={step === 'sent'}
                            rows={10}
                            style={{
                                minHeight: 200,
                                background: step === 'sent' ? 'var(--bg-glass)' : undefined,
                            }}
                        />
                    </div>

                    {step === 'generated' && (
                        <div className="btn-group">
                            <button
                                className="btn btn-success"
                                onClick={handleApprove}
                                disabled={loading || !editedReply.trim()}
                            >
                                {loading ? <span className="spinner" /> : '✅'} Approve & Send
                            </button>

                            <button
                                className="btn btn-outline"
                                onClick={() => handleRegenerate(tone)}
                                disabled={loading}
                            >
                                🔄 Regenerate
                            </button>

                            {['formal', 'friendly', 'concise'].filter(t => t !== tone).map(t => (
                                <button
                                    key={t}
                                    className="btn btn-sm btn-outline"
                                    onClick={() => handleRegenerate(t)}
                                    disabled={loading}
                                >
                                    Try {t}
                                </button>
                            ))}
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}
