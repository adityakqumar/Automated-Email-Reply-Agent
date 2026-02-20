import React from 'react';

/**
 * EmailInput — Textarea for pasting raw email text,
 * tone selector, sample-email quick-load pills, and the process button.
 */
export default function EmailInput({
  emailText,
  setEmailText,
  tone,
  setTone,
  onProcess,
  loading,
  disabled,
  testEmails,
  onReset,
  step,
}) {
  const loadSample = (sample) => {
    setEmailText(sample.email_text);
  };

  // Colour label for the sample pill based on expected intent
  const intentIcon = {
    job_inquiry: '💼',
    meeting_request: '📅',
    support_request: '🛠️',
    sales: '💰',
    spam: '🚫',
    other: '📌',
  };

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div className="card-header">
        <h3 className="card-title">
          <span className="icon">📨</span> Email Input
        </h3>
        {step !== 'input' && (
          <button className="btn btn-sm btn-outline" onClick={onReset}>
            ↻ New Email
          </button>
        )}
      </div>

      <div className="form-group">
        <label htmlFor="email-input">Paste email text</label>
        <textarea
          id="email-input"
          placeholder={"From: sender@example.com\nSubject: Hello\n\nYour email body here..."}
          value={emailText}
          onChange={(e) => setEmailText(e.target.value)}
          disabled={disabled && step !== 'input'}
          rows={8}
        />
      </div>

      <div className="form-row">
        <div className="form-group" style={{ maxWidth: 200 }}>
          <label htmlFor="tone-select">Reply tone</label>
          <select
            id="tone-select"
            value={tone}
            onChange={(e) => setTone(e.target.value)}
            disabled={disabled && step !== 'input'}
          >
            <option value="formal">🎩 Formal</option>
            <option value="friendly">😊 Friendly</option>
            <option value="concise">⚡ Concise</option>
          </select>
        </div>

        <button
          className="btn btn-primary"
          onClick={onProcess}
          disabled={loading || !emailText.trim() || (disabled && step !== 'input')}
          style={{ alignSelf: 'flex-end', marginBottom: 16 }}
        >
          {loading ? (
            <>
              <span className="spinner" /> Processing…
            </>
          ) : (
            '🚀 Analyze & Generate Reply'
          )}
        </button>
      </div>

      {/* Sample email quick-load pills */}
      {testEmails.length > 0 && step === 'input' && (
        <div>
          <label style={{ marginBottom: 8 }}>Quick load a sample email</label>
          <div className="sample-pills">
            {testEmails.slice(0, 8).map((sample) => (
              <button
                key={sample.id}
                className="sample-pill"
                onClick={() => loadSample(sample)}
                title={sample.subject}
              >
                {intentIcon[sample.expected_intent] || '📧'}{' '}
                {sample.subject.length > 30
                  ? sample.subject.substring(0, 30) + '…'
                  : sample.subject}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
