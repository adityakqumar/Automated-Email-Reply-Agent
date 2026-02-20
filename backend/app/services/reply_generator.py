"""
Reply Generator Service — Production Grade
============================================
Generates polite, professional email replies using the LLM with
intent-specific strategies and tone calibration.

Prompt Engineering Techniques:
  • Persona-driven system prompt — executive assistant persona
  • Intent-specific reply strategies — different guidelines per category
  • Tone calibration with word-level examples for each tone preset
  • Output quality guardrails — banned phrases, structure requirements
  • Context injection — formatted conversation history for personalisation
  • Structured JSON via response_format + Pydantic validation
"""

from __future__ import annotations

import logging
from typing import Dict, Optional

from ..config import settings
from ..schemas import ReplyOutput, ReplyResult
from .llm_client import call_llm, is_llm_available, LLMRetryExhausted

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════
# System Prompt — Persona + strategies + guardrails
# ═══════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """You are a polished executive assistant writing email replies on behalf of a busy professional.
You have a reputation for crafting replies that are clear, warm, and action-oriented.

## Intent-Specific Reply Strategies

Apply the strategy that matches the email's intent:

### job_inquiry
- Express genuine interest and appreciation for reaching out.
- Mention willingness to learn more about the role/opportunity.
- Suggest a concrete next step (call, sharing availability).
- If the user is a candidate: acknowledge their qualifications.
- If the user is a recruiter: show professional curiosity.

### meeting_request
- Confirm willingness to meet.
- If specific times are proposed: acknowledge them (don't just ignore).
- If no times proposed: ask for 2-3 available slots.
- Mention the meeting format if relevant (Zoom, in-person, etc.).

### support_request
- Lead with empathy — acknowledge the frustration or inconvenience.
- Confirm you understand the specific issue.
- Provide a clear timeline or next step for resolution.
- Never be dismissive. Use phrases like "I understand how frustrating..."

### sales
- Acknowledge the offer professionally without committing.
- Express measured interest — "I'd like to learn more."
- Ask for specific details (pricing, features, case studies).
- Keep the door open without over-promising.

### spam
- Generate a brief note indicating the email is spam.
- No greeting or signature needed.
- Body: "This email has been identified as spam and does not require a response."

### other
- Acknowledge the email warmly.
- Address the content directly.
- End with an open, friendly closing.

## Tone Calibration

{tone_instructions}

## Output Quality Guardrails

### NEVER use these filler phrases:
- "I hope this email finds you well"
- "Per our previous conversation"
- "Please do not hesitate to contact me"
- "At your earliest convenience" (too vague — give a specific timeframe instead)
- "Touching base"

### ALWAYS:
- Keep paragraphs short (2-3 sentences max).
- Use active voice.
- Make the call_to_action specific and time-bound when possible.
- The suggested_subject should start with "Re: " followed by a relevant subject.

## Output Format
Respond with ONLY valid JSON:
{{
    "greeting": "<appropriate greeting>",
    "body": "<main reply, 1-3 short paragraphs>",
    "call_to_action": "<specific next step>",
    "signature": "[Your Name]",
    "suggested_subject": "<reply subject line>"
}}"""

# ═══════════════════════════════════════════════════════════════════════════
# Tone instruction blocks (injected into system prompt)
# ═══════════════════════════════════════════════════════════════════════════

TONE_INSTRUCTIONS = {
    "formal": """### Tone: FORMAL
- Use complete sentences, proper grammar, no contractions.
- Address the recipient by title or full name when known (e.g. "Dear Ms. Johnson").
- Vocabulary: "I would be pleased to", "Kindly", "I appreciate your".
- Avoid casual language, exclamation marks, or emojis.
- Example greeting: "Dear Ms. Johnson," or "Dear Hiring Team,"
- Example closing: "I look forward to your response."
""",
    "friendly": """### Tone: FRIENDLY
- Use a warm, conversational style. Contractions are fine ("I'd", "let's").
- Use the recipient's first name if available.
- Vocabulary: "Thanks so much!", "I'd love to", "Sounds great".
- Light enthusiasm is welcome, but stay professional — no slang.
- Example greeting: "Hi Sarah!" or "Hey there,"
- Example closing: "Looking forward to chatting!"
""",
    "concise": """### Tone: CONCISE
- Maximum 3-4 sentences total across all sections.
- No filler whatsoever. Every word must earn its place.
- Use bullet points if listing items.
- Vocabulary: short, punchy words. "Got it", "Works for me", "Let's do it".
- Example greeting: "Hi,"
- Example closing: "Let me know."
""",
}

# ═══════════════════════════════════════════════════════════════════════════
# User Prompt Template
# ═══════════════════════════════════════════════════════════════════════════

USER_PROMPT = """Generate a reply to this email.

Intent classification: **{intent}**

{context_block}

Original email:
---
Subject: {subject}
From: {sender}

{body}
---"""


# ═══════════════════════════════════════════════════════════════════════════
# LLM-based generation
# ═══════════════════════════════════════════════════════════════════════════

def generate_with_llm(
    body: str,
    intent: str,
    tone: str = "formal",
    subject: str = "",
    sender: str = "",
    context: str = "",
) -> ReplyResult:
    """
    Generate a reply using the LLM with intent-specific strategies.
    Returns a validated ReplyResult.
    """
    tone_block = TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS["formal"])
    system = SYSTEM_PROMPT.format(tone_instructions=tone_block)

    context_block = ""
    if context:
        context_block = (
            "## Past Conversation Context (use for personalisation)\n"
            f"{context}\n"
        )

    user = USER_PROMPT.format(
        body=body,
        intent=intent,
        subject=subject or "(no subject)",
        sender=sender or "(unknown sender)",
        context_block=context_block,
    )

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

    output: ReplyOutput = call_llm(
        messages=messages,
        response_model=ReplyOutput,
        temperature=settings.LLM_REPLY_TEMP,
        max_tokens=600,
    )

    full_reply = _assemble_full_reply(output)

    return ReplyResult(
        greeting=output.greeting,
        body=output.body,
        call_to_action=output.call_to_action,
        signature=output.signature,
        suggested_subject=output.suggested_subject,
        full_reply=full_reply,
        generator="llm",
    )


def _assemble_full_reply(output: ReplyOutput) -> str:
    """Concatenate structured reply parts into a single text block."""
    parts = []
    if output.greeting:
        parts.append(output.greeting)
    if output.body:
        parts.append("")  # Blank line after greeting
        parts.append(output.body)
    if output.call_to_action:
        parts.append("")
        parts.append(output.call_to_action)
    if output.signature:
        parts.append("")
        parts.append(output.signature)
    return "\n".join(parts)


# ═══════════════════════════════════════════════════════════════════════════
# Template-based fallback
# ═══════════════════════════════════════════════════════════════════════════

TEMPLATES: Dict[str, Dict[str, str]] = {
    "job_inquiry": {
        "greeting": "Dear {sender_name},",
        "body": "Thank you for reaching out regarding the opportunity. I appreciate your interest and would like to learn more about the role and how my experience aligns with your team's needs.",
        "call_to_action": "Could we schedule a brief call this week to discuss the next steps?",
        "signature": "[Your Name]",
        "suggested_subject": "Re: Job Opportunity Discussion",
    },
    "meeting_request": {
        "greeting": "Hi {sender_name},",
        "body": "Thank you for the meeting request. I'd be happy to connect and discuss this further.",
        "call_to_action": "Please share a few available time slots, and I'll confirm the most suitable one.",
        "signature": "[Your Name]",
        "suggested_subject": "Re: Meeting Request",
    },
    "support_request": {
        "greeting": "Hello {sender_name},",
        "body": "I understand how frustrating this must be, and I want to help resolve it as quickly as possible. I've noted the details you've provided and will investigate right away.",
        "call_to_action": "I'll follow up with an update within 24 hours. Please share any additional details that could help us diagnose the issue faster.",
        "signature": "[Your Name]",
        "suggested_subject": "Re: Support Request — We're On It",
    },
    "sales": {
        "greeting": "Hello {sender_name},",
        "body": "Thank you for the proposal. I've reviewed the information and appreciate you thinking of us.",
        "call_to_action": "Could you please send over detailed pricing and a case study? I'd like to evaluate this properly before taking the next step.",
        "signature": "[Your Name]",
        "suggested_subject": "Re: Your Proposal",
    },
    "spam": {
        "greeting": "",
        "body": "This email has been identified as spam and does not require a response.",
        "call_to_action": "",
        "signature": "",
        "suggested_subject": "",
    },
    "other": {
        "greeting": "Hello {sender_name},",
        "body": "Thank you for your email. I've reviewed your message and appreciate you reaching out.",
        "call_to_action": "Let me know if there's anything specific you'd like to discuss further.",
        "signature": "[Your Name]",
        "suggested_subject": "Re: Your Email",
    },
}


def generate_with_template(intent: str, sender: str = "") -> ReplyResult:
    """
    Template-based reply fallback when the LLM is unavailable.
    """
    template = TEMPLATES.get(intent, TEMPLATES["other"])
    sender_name = sender.split("<")[0].strip() if sender else "there"

    greeting = template["greeting"].format(sender_name=sender_name)
    body = template["body"]
    cta = template["call_to_action"]
    signature = template["signature"]
    suggested_subject = template["suggested_subject"]

    # Assemble into ReplyOutput for consistent assembly
    output = ReplyOutput(
        greeting=greeting,
        body=body,
        call_to_action=cta,
        signature=signature,
        suggested_subject=suggested_subject,
    )
    full_reply = _assemble_full_reply(output)

    return ReplyResult(
        greeting=greeting,
        body=body,
        call_to_action=cta,
        signature=signature,
        suggested_subject=suggested_subject,
        full_reply=full_reply,
        generator="template",
    )


# ═══════════════════════════════════════════════════════════════════════════
# Public API
# ═══════════════════════════════════════════════════════════════════════════

def generate_reply(
    body: str,
    intent: str,
    tone: str = "formal",
    subject: str = "",
    sender: str = "",
    context: str = "",
) -> ReplyResult:
    """
    Generate a professional email reply.

    Strategy:
      1. If OpenAI key is configured → use LLM with intent-specific prompts.
      2. If LLM fails after retries → fall back to templates.
      3. If no key → templates immediately.

    Returns a ReplyResult with structured reply parts and metadata.
    """
    if not is_llm_available():
        logger.warning("No valid OpenAI API key — using template-based replies.")
        return generate_with_template(intent, sender)

    try:
        return generate_with_llm(body, intent, tone, subject, sender, context)
    except LLMRetryExhausted as exc:
        logger.error("LLM reply generation exhausted retries: %s — using template.", exc)
        return generate_with_template(intent, sender)
    except Exception as exc:
        logger.error("Unexpected generator error: %s — using template.", exc)
        return generate_with_template(intent, sender)
