"""
Email Parser Service
--------------------
Responsible for:
  1. Extracting sender, subject, and body from raw email text.
  2. Stripping HTML tags and normalizing whitespace.
  3. Running a simple rule-based spam keyword detection layer.
"""

import re
from typing import Dict

# ---------------------------------------------------------------------------
# Spam detection keywords (rule-based layer, runs BEFORE the LLM)
# ---------------------------------------------------------------------------
SPAM_KEYWORDS = [
    "click here", "act now", "limited time", "winner", "congratulations",
    "free money", "no obligation", "risk-free", "urgent action",
    "you've been selected", "unsubscribe", "buy now", "order now",
    "special promotion", "100% free", "double your income",
    "nigerian prince", "wire transfer", "lottery", "million dollars",
    "viagra", "casino", "crypto opportunity", "guaranteed income",
]

SPAM_THRESHOLD = 2  # Need ≥ 2 keyword hits to flag as rule-based spam


def strip_html(text: str) -> str:
    """Remove HTML tags from the input text."""
    clean = re.sub(r"<[^>]+>", " ", text)
    return clean


def normalize_whitespace(text: str) -> str:
    """Collapse multiple whitespace characters into single spaces and strip."""
    return re.sub(r"\s+", " ", text).strip()


def extract_email_parts(raw_email: str) -> Dict[str, str]:
    """
    Parse a raw email string and extract structured components.

    Supports two formats:
      1. Header-style:  From: … / Subject: … followed by body
      2. Plain text:    Entire text treated as body

    Returns dict with keys: sender, subject, body
    """
    sender = ""
    subject = ""
    body = raw_email.strip()

    # Try to extract From: header
    from_match = re.search(r"(?i)^From:\s*(.+)$", raw_email, re.MULTILINE)
    if from_match:
        sender = from_match.group(1).strip()

    # Try to extract Subject: header
    subject_match = re.search(r"(?i)^Subject:\s*(.+)$", raw_email, re.MULTILINE)
    if subject_match:
        subject = subject_match.group(1).strip()

    # If headers were found, body is everything after the last header block
    if from_match or subject_match:
        # Find the position after the last header line
        header_lines = []
        lines = raw_email.split("\n")
        body_start_idx = 0

        for idx, line in enumerate(lines):
            stripped = line.strip()
            if re.match(r"(?i)^(from|to|subject|date|cc|bcc):\s*", stripped):
                body_start_idx = idx + 1
            elif stripped == "" and body_start_idx > 0:
                # Empty line after headers — body starts here
                body_start_idx = idx + 1
                break

        body = "\n".join(lines[body_start_idx:]).strip()

    # Clean up the body
    body = strip_html(body)
    body = normalize_whitespace(body)

    return {
        "sender": sender,
        "subject": subject,
        "body": body,
    }


def detect_spam_keywords(text: str) -> Dict:
    """
    Lightweight rule-based spam check that runs independently of the LLM.

    Returns:
        dict with `is_spam` (bool) and `matched_keywords` (list)
    """
    lower_text = text.lower()
    matched = [kw for kw in SPAM_KEYWORDS if kw in lower_text]

    return {
        "is_spam": len(matched) >= SPAM_THRESHOLD,
        "matched_keywords": matched,
        "spam_score": len(matched),
    }


def parse_email(raw_email: str) -> Dict:
    """
    Full parsing pipeline: extract parts → clean → spam check.

    Returns a unified dict ready for downstream services.
    """
    parts = extract_email_parts(raw_email)
    spam_result = detect_spam_keywords(raw_email)

    return {
        "sender": parts["sender"],
        "subject": parts["subject"],
        "body": parts["body"],
        "is_spam_rule": spam_result["is_spam"],
        "spam_keywords_matched": spam_result["matched_keywords"],
        "spam_score": spam_result["spam_score"],
    }
