"""
Database layer — SQLAlchemy ORM models and session management.

Uses SQLite for lightweight, zero-config storage of email logs.
All processed emails, classifications, and replies are persisted here.
"""

from sqlalchemy import create_engine, Column, Integer, String, Text, Float, DateTime, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timezone
import enum

from .config import settings

# ---------------------------------------------------------------------------
# Engine & Session
# ---------------------------------------------------------------------------

# connect_args needed for SQLite to allow multi-threaded access
engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=settings.DEBUG,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class IntentCategory(str, enum.Enum):
    """Supported email intent categories."""
    JOB_INQUIRY = "job_inquiry"
    MEETING_REQUEST = "meeting_request"
    SUPPORT_REQUEST = "support_request"
    SALES = "sales"
    SPAM = "spam"
    OTHER = "other"


class EmailStatus(str, enum.Enum):
    """Lifecycle status of a processed email."""
    CLASSIFIED = "classified"
    DRAFT_GENERATED = "draft_generated"
    APPROVED = "approved"
    REJECTED = "rejected"


class FeedbackType(str, enum.Enum):
    """User feedback on the generated reply."""
    THUMBS_UP = "thumbs_up"
    THUMBS_DOWN = "thumbs_down"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class EmailLog(Base):
    """Stores every email processed through the agent pipeline."""

    __tablename__ = "email_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # Original email fields
    original_email = Column(Text, nullable=False)
    sender = Column(String(255), default="")
    subject = Column(String(500), default="")

    # Classification
    intent = Column(String(50), default="")
    confidence = Column(Float, default=0.0)
    classification_reasoning = Column(Text, default="")

    # Reply
    generated_reply = Column(Text, default="")
    approved_reply = Column(Text, default="")
    suggested_subject = Column(String(500), default="")
    tone = Column(String(50), default="formal")

    # Status & feedback
    status = Column(String(50), default=EmailStatus.CLASSIFIED.value)
    feedback = Column(String(20), default="")

    # Spam detection
    is_spam_rule = Column(Integer, default=0)  # 1 if rule-based spam detected

    # Timestamps
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        """Serialize the model to a plain dictionary for JSON responses."""
        return {
            "id": self.id,
            "original_email": self.original_email,
            "sender": self.sender,
            "subject": self.subject,
            "intent": self.intent,
            "confidence": self.confidence,
            "classification_reasoning": self.classification_reasoning,
            "generated_reply": self.generated_reply,
            "approved_reply": self.approved_reply,
            "suggested_subject": self.suggested_subject,
            "tone": self.tone,
            "status": self.status,
            "feedback": self.feedback,
            "is_spam_rule": bool(self.is_spam_rule),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ---------------------------------------------------------------------------
# Table creation helper
# ---------------------------------------------------------------------------

def init_db():
    """Create all tables if they don't already exist."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency — yields a scoped session and cleans up after."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
