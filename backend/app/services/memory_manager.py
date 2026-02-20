"""
Memory Manager Service
-----------------------
Provides context memory by storing and retrieving past email conversations
from the SQLite database.  When generating a new reply, the manager fetches
relevant prior interactions so the LLM can personalize its response.
"""

import logging
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc

from ..database import EmailLog

logger = logging.getLogger(__name__)

# Maximum number of past conversations to include as context
MAX_CONTEXT_ITEMS = 5


def store_email_log(
    db: Session,
    original_email: str,
    sender: str = "",
    subject: str = "",
    intent: str = "",
    confidence: float = 0.0,
    classification_reasoning: str = "",
    generated_reply: str = "",
    suggested_subject: str = "",
    tone: str = "formal",
    status: str = "classified",
    is_spam_rule: bool = False,
) -> EmailLog:
    """
    Persist a new email interaction to the database.

    Returns the created EmailLog ORM instance.
    """
    log = EmailLog(
        original_email=original_email,
        sender=sender,
        subject=subject,
        intent=intent,
        confidence=confidence,
        classification_reasoning=classification_reasoning,
        generated_reply=generated_reply,
        suggested_subject=suggested_subject,
        tone=tone,
        status=status,
        is_spam_rule=1 if is_spam_rule else 0,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    logger.info("Stored email log id=%s intent=%s", log.id, log.intent)
    return log


def update_email_log(
    db: Session,
    log_id: int,
    **kwargs,
) -> Optional[EmailLog]:
    """
    Update an existing email log entry by its ID.

    Accepts any column name as keyword argument.
    """
    log = db.query(EmailLog).filter(EmailLog.id == log_id).first()
    if not log:
        logger.warning("Email log id=%s not found for update.", log_id)
        return None

    for key, value in kwargs.items():
        if hasattr(log, key):
            setattr(log, key, value)

    db.commit()
    db.refresh(log)
    return log


def get_email_log(db: Session, log_id: int) -> Optional[Dict]:
    """Fetch a single email log by ID and return as dict."""
    log = db.query(EmailLog).filter(EmailLog.id == log_id).first()
    return log.to_dict() if log else None


def get_all_logs(db: Session, limit: int = 50, offset: int = 0) -> List[Dict]:
    """Retrieve email logs in reverse-chronological order with pagination."""
    logs = (
        db.query(EmailLog)
        .order_by(desc(EmailLog.created_at))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [log.to_dict() for log in logs]


def get_similar_context(db: Session, intent: str, sender: str = "", limit: int = MAX_CONTEXT_ITEMS) -> str:
    """
    Retrieve past conversations that are relevant to the current email.

    Strategy:
      1. First look for emails from the same sender (conversation history).
      2. Then fill up with emails of the same intent category.

    Returns a formatted string suitable for inclusion in the LLM prompt.
    """
    context_items: List[EmailLog] = []

    # Priority 1: Same sender
    if sender:
        same_sender = (
            db.query(EmailLog)
            .filter(EmailLog.sender == sender, EmailLog.approved_reply != "")
            .order_by(desc(EmailLog.created_at))
            .limit(limit)
            .all()
        )
        context_items.extend(same_sender)

    # Priority 2: Same intent (fill remaining slots)
    remaining = limit - len(context_items)
    if remaining > 0:
        existing_ids = {item.id for item in context_items}
        same_intent = (
            db.query(EmailLog)
            .filter(
                EmailLog.intent == intent,
                EmailLog.approved_reply != "",
                EmailLog.id.notin_(existing_ids) if existing_ids else True,
            )
            .order_by(desc(EmailLog.created_at))
            .limit(remaining)
            .all()
        )
        context_items.extend(same_intent)

    if not context_items:
        return ""

    # Format as a readable context string
    parts = []
    for item in context_items:
        parts.append(
            f"[Past email — intent: {item.intent}]\n"
            f"From: {item.sender}\n"
            f"Email: {item.original_email[:200]}...\n"
            f"Reply: {item.approved_reply[:200]}...\n"
        )

    return "\n---\n".join(parts)
