"""
Intent Classifier Service — Production Grade
==============================================
Classifies emails into one of six intent categories using a combination
of LLM-based chain-of-thought reasoning and rule-based fallback.

Prompt Engineering Techniques:
  • Role anchoring — specialist persona for consistent behaviour
  • Chain-of-thought — model reasons BEFORE classifying
  • Few-shot examples — 2 in-context examples per call
  • Negative definitions — what each category is NOT
  • Key signal extraction — transparent evidence for the decision
  • Structured JSON via response_format + Pydantic validation
"""

from __future__ import annotations

import logging
from typing import Dict

from ..config import settings
from ..schemas import ClassificationOutput, ClassificationResult
from .llm_client import call_llm, is_llm_available, LLMRetryExhausted

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════
# System Prompt — Role anchoring + output schema definition
# ═══════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """You are a senior email triage specialist at a Fortune 500 company.
You have processed over 100,000 emails and can instantly recognise patterns.

Your job: classify the email below into EXACTLY ONE intent category and explain your reasoning.

## Categories (with negative definitions)

1. **job_inquiry** — Job applications, recruitment outreach, career conversations.
   - IS: "I'm interested in the developer position", recruiter reaching out about a role.
   - IS NOT: Sales pitches disguised as "opportunities", meeting requests about projects.

2. **meeting_request** — Scheduling calls, meetings, appointments, sync-ups.
   - IS: "Can we meet Thursday?", "Let's schedule a call", calendar invites.
   - IS NOT: A recruiter asking to "discuss a role" (that's job_inquiry), support asking for a callback.

3. **support_request** — Bug reports, help requests, technical issues, complaints.
   - IS: "The export feature is broken", "I need help with my account", error reports.
   - IS NOT: Feature requests (other), general feedback without a specific issue.

4. **sales** — Product offers, partnership proposals, pricing inquiries, demos.
   - IS: "We'd like to offer you 40% off", "Let's explore a partnership", B2B proposals.
   - IS NOT: Spam/scam emails (spam), legitimate business correspondence (other).

5. **spam** — Phishing, scams, unsolicited mass marketing, too-good-to-be-true offers.
   - IS: Nigerian prince, lottery wins, fake account alerts, "Click here NOW".
   - IS NOT: Legitimate marketing from known vendors (sales), newsletters (other).

6. **other** — Personal emails, newsletters, thank-you notes, research, anything else.
   - IS: Family emails, weekly digests, congratulations, collaboration requests.

## Edge Cases
- A recruiter emailing about a job who also proposes a meeting → **job_inquiry** (primary intent wins).
- A sales email with urgency language but from a real company → **sales** (not spam).
- An angry customer complaining about a bug → **support_request** (not other).

## Output Format
Respond with ONLY valid JSON matching this schema:
{
    "intent": "<one of: job_inquiry, meeting_request, support_request, sales, spam, other>",
    "confidence": <float 0.0 to 1.0>,
    "reasoning": "<Step 1: Identify key signals. Step 2: Consider categories. Step 3: Final decision.>",
    "key_signals": ["<signal 1>", "<signal 2>", ...]
}"""


# ═══════════════════════════════════════════════════════════════════════════
# User Prompt Template — Few-shot examples + target email
# ═══════════════════════════════════════════════════════════════════════════

USER_PROMPT = """Here are two example classifications to calibrate your judgement:

### Example 1
Email:
Subject: Senior Developer Position at TechCorp
From: recruiter@techcorp.com
Body: "Hi, I came across your profile and think you'd be a great fit for our Senior Developer role. Would you be interested in discussing this opportunity?"

Classification:
{{"intent": "job_inquiry", "confidence": 0.95, "reasoning": "Step 1: Key signals are 'Developer Position', 'great fit for our role', 'discussing this opportunity' — all recruitment language. Step 2: Could be meeting_request (proposes discussion) but primary intent is recruitment. Step 3: job_inquiry.", "key_signals": ["Senior Developer Position", "great fit for our role", "discussing this opportunity"]}}

### Example 2
Email:
Subject: URGENT: Verify your account NOW
From: security@bankfraud.net
Body: "Your account will be suspended in 24 hours! Click here immediately to verify: http://fake-link.xyz"

Classification:
{{"intent": "spam", "confidence": 0.98, "reasoning": "Step 1: Urgency language ('URGENT', 'NOW', '24 hours'), suspicious domain (bankfraud.net), fake link. Step 2: No legitimate bank uses these tactics. Step 3: Clear phishing attempt → spam.", "key_signals": ["URGENT", "suspended in 24 hours", "bankfraud.net", "fake-link.xyz"]}}

---

Now classify THIS email:

Subject: {subject}
From: {sender}

{body}"""


# ═══════════════════════════════════════════════════════════════════════════
# LLM-based classification (with retry + schema validation)
# ═══════════════════════════════════════════════════════════════════════════

def classify_with_llm(body: str, subject: str = "", sender: str = "") -> ClassificationResult:
    """
    Send the email to the LLM with chain-of-thought prompting.
    Returns a validated ClassificationResult.
    """
    user_prompt = USER_PROMPT.format(
        body=body,
        subject=subject or "(no subject)",
        sender=sender or "(unknown sender)",
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    # call_llm handles retries, JSON parsing, and Pydantic validation
    output: ClassificationOutput = call_llm(
        messages=messages,
        response_model=ClassificationOutput,
        temperature=settings.LLM_CLASSIFICATION_TEMP,
        max_tokens=400,
    )

    return ClassificationResult(
        intent=output.intent,
        confidence=output.confidence,
        reasoning=output.reasoning,
        key_signals=output.key_signals,
        classifier="llm",
    )


# ═══════════════════════════════════════════════════════════════════════════
# Rule-based fallback (no API key / all retries exhausted)
# ═══════════════════════════════════════════════════════════════════════════

KEYWORD_RULES: Dict[str, list[str]] = {
    "job_inquiry": [
        "resume", "job", "hiring", "position", "career", "apply",
        "application", "candidate", "recruit", "role", "developer",
        "engineer", "salary", "contract", "full-time", "part-time",
    ],
    "meeting_request": [
        "meeting", "schedule", "call", "calendar", "appointment",
        "zoom", "teams", "available", "catch-up", "sync", "standup",
        "kickoff", "slot", "time works",
    ],
    "support_request": [
        "help", "issue", "problem", "support", "error", "bug",
        "not working", "broken", "fix", "crash", "fails", "ticket",
        "urgent", "critical", "blocker", "escalate",
    ],
    "sales": [
        "offer", "pricing", "partnership", "deal", "proposal",
        "discount", "subscribe", "demo", "trial", "ROI",
        "enterprise", "platform", "solution", "integration",
    ],
    "spam": [
        "click here", "winner", "free money", "congratulations",
        "act now", "unsubscribe", "lottery", "nigerian prince",
        "guaranteed income", "risk-free", "wire transfer",
        "million dollars", "crypto opportunity",
    ],
}


def classify_with_rules(body: str, subject: str = "") -> ClassificationResult:
    """
    Keyword-scoring fallback classifier.
    Scores each category by counting keyword hits and normalises confidence.
    """
    combined = f"{subject} {body}".lower()
    scores: Dict[str, int] = {}

    for intent, keywords in KEYWORD_RULES.items():
        scores[intent] = sum(1 for kw in keywords if kw in combined)

    best_intent = max(scores, key=scores.get)
    best_score = scores[best_intent]

    if best_score == 0:
        return ClassificationResult(
            intent="other",
            confidence=0.3,
            reasoning="No strong keyword signals detected (fallback classifier).",
            key_signals=[],
            classifier="rule_based",
        )

    # Normalise confidence: cap at 0.80 for rule-based
    confidence = min(0.80, 0.30 + (best_score * 0.10))
    matched_keywords = [kw for kw in KEYWORD_RULES[best_intent] if kw in combined]

    return ClassificationResult(
        intent=best_intent,
        confidence=round(confidence, 2),
        reasoning=f"Rule-based classification: matched {best_score} keyword(s) for '{best_intent}'.",
        key_signals=matched_keywords[:5],  # Cap at 5 for readability
        classifier="rule_based",
    )


# ═══════════════════════════════════════════════════════════════════════════
# Public API
# ═══════════════════════════════════════════════════════════════════════════

def classify_intent(body: str, subject: str = "", sender: str = "") -> ClassificationResult:
    """
    Classify the email intent.

    Strategy:
      1. If an OpenAI key is configured → use LLM with chain-of-thought.
      2. If LLM call fails after retries → fall back to keyword rules.
      3. If no key at all → go straight to rules.

    Returns a ClassificationResult with intent, confidence, reasoning,
    key_signals, and which classifier was used.
    """
    if not is_llm_available():
        logger.warning("No valid OpenAI API key — using rule-based classifier.")
        return classify_with_rules(body, subject)

    try:
        return classify_with_llm(body, subject, sender)
    except LLMRetryExhausted as exc:
        logger.error("LLM classification exhausted all retries: %s — falling back to rules.", exc)
        return classify_with_rules(body, subject)
    except Exception as exc:
        logger.error("Unexpected classifier error: %s — falling back to rules.", exc)
        return classify_with_rules(body, subject)
