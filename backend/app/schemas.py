"""
Pydantic Schemas — Structured request/response models for the entire API.

Every LLM output is validated through these models, guaranteeing type-safe,
well-formed JSON in all responses.  API endpoints use the Response wrappers
to ensure consistent structure across the board.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════════════════════
# Enums
# ═══════════════════════════════════════════════════════════════════════════

class IntentEnum(str, Enum):
    """The six supported intent categories."""
    JOB_INQUIRY = "job_inquiry"
    MEETING_REQUEST = "meeting_request"
    SUPPORT_REQUEST = "support_request"
    SALES = "sales"
    SPAM = "spam"
    OTHER = "other"


class ToneEnum(str, Enum):
    """Reply tone presets."""
    FORMAL = "formal"
    FRIENDLY = "friendly"
    CONCISE = "concise"


class FeedbackEnum(str, Enum):
    THUMBS_UP = "thumbs_up"
    THUMBS_DOWN = "thumbs_down"


# ═══════════════════════════════════════════════════════════════════════════
# LLM Output Models  (validated AFTER the LLM responds)
# ═══════════════════════════════════════════════════════════════════════════

class ClassificationOutput(BaseModel):
    """
    Structured output from the intent classification LLM call.

    The model MUST emit valid JSON conforming to this schema.
    """
    intent: Literal[
        "job_inquiry", "meeting_request", "support_request",
        "sales", "spam", "other"
    ] = Field(..., description="One of the six intent categories")
    confidence: float = Field(
        ..., ge=0.0, le=1.0,
        description="How confident the model is in its classification (0.0–1.0)"
    )
    reasoning: str = Field(
        ..., description="Step-by-step reasoning for the classification decision"
    )
    key_signals: List[str] = Field(
        default_factory=list,
        description="Specific phrases or signals in the email that drove the decision"
    )


class ReplyOutput(BaseModel):
    """
    Structured output from the reply generation LLM call.
    """
    greeting: str = Field(..., description="Opening greeting line")
    body: str = Field(
        ..., description="Main reply content — one or more paragraphs"
    )
    call_to_action: str = Field(
        ..., description="Specific, actionable next step"
    )
    signature: str = Field(
        default="[Your Name]", description="Closing signature"
    )
    suggested_subject: str = Field(
        ..., description="Suggested reply subject line"
    )


# ═══════════════════════════════════════════════════════════════════════════
# Parsed Email
# ═══════════════════════════════════════════════════════════════════════════

class ParsedEmail(BaseModel):
    sender: str = ""
    subject: str = ""
    body: str = ""
    is_spam_rule: bool = False
    spam_keywords_matched: List[str] = Field(default_factory=list)
    spam_score: int = 0


# ═══════════════════════════════════════════════════════════════════════════
# Classification Result (combines LLM output + metadata)
# ═══════════════════════════════════════════════════════════════════════════

class ClassificationResult(BaseModel):
    intent: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = ""
    key_signals: List[str] = Field(default_factory=list)
    classifier: Literal["llm", "rule_based"] = "rule_based"


# ═══════════════════════════════════════════════════════════════════════════
# Reply Result (combines LLM output + metadata)
# ═══════════════════════════════════════════════════════════════════════════

class ReplyResult(BaseModel):
    greeting: str = ""
    body: str = ""
    call_to_action: str = ""
    signature: str = "[Your Name]"
    suggested_subject: str = ""
    full_reply: str = ""
    generator: Literal["llm", "template"] = "template"


# ═══════════════════════════════════════════════════════════════════════════
# API Request Schemas
# ═══════════════════════════════════════════════════════════════════════════

class ClassifyRequest(BaseModel):
    email_text: str = Field(..., min_length=1, description="Raw email text")

class GenerateReplyRequest(BaseModel):
    email_text: str = Field(..., min_length=1)
    intent: str = "other"
    tone: ToneEnum = ToneEnum.FORMAL

class ProcessRequest(BaseModel):
    """Full pipeline: classify + generate in one call."""
    email_text: str = Field(..., min_length=1)
    tone: ToneEnum = ToneEnum.FORMAL

class ApproveRequest(BaseModel):
    log_id: int
    approved_reply: str = Field(..., min_length=1)

class RegenerateRequest(BaseModel):
    log_id: int
    tone: ToneEnum = ToneEnum.FORMAL
    feedback: str = ""

class FeedbackRequest(BaseModel):
    log_id: int
    feedback: FeedbackEnum


# ═══════════════════════════════════════════════════════════════════════════
# API Response Schemas
# ═══════════════════════════════════════════════════════════════════════════

class ErrorResponse(BaseModel):
    status: str = "error"
    message: str
    request_id: Optional[str] = None

class ClassifyResponse(BaseModel):
    status: str = "success"
    parsed: ParsedEmail
    classification: ClassificationResult

class GenerateReplyResponse(BaseModel):
    status: str = "success"
    reply: ReplyResult

class ProcessResponse(BaseModel):
    status: str = "success"
    log_id: int
    parsed: ParsedEmail
    classification: ClassificationResult
    reply: ReplyResult

class ApproveResponse(BaseModel):
    status: str = "success"
    message: str = "Reply approved."
    log: dict  # Serialised EmailLog

class RegenerateResponse(BaseModel):
    status: str = "success"
    reply: ReplyResult

class HistoryResponse(BaseModel):
    status: str = "success"
    count: int
    logs: List[dict]

class FeedbackResponse(BaseModel):
    status: str = "success"
    message: str

class TestEmailsResponse(BaseModel):
    status: str = "success"
    count: int
    emails: List[dict]

class HealthResponse(BaseModel):
    message: str
    version: str


# ═══════════════════════════════════════════════════════════════════════════
# Inbox Flow Schemas
# ═══════════════════════════════════════════════════════════════════════════

class InboxEmail(BaseModel):
    """A single email from the user's Gmail inbox."""
    id: str
    sender: str = ""
    subject: str = ""
    body: str = ""
    date: str = ""
    is_read: bool = False

class InboxResponse(BaseModel):
    status: str = "success"
    count: int
    emails: List[InboxEmail]

class GenerateForEmailRequest(BaseModel):
    """Request to generate an AI reply for a specific inbox email."""
    sender: str = Field(..., min_length=1)
    subject: str = ""
    body: str = Field(..., min_length=1)
    tone: ToneEnum = ToneEnum.FORMAL

class GenerateForEmailResponse(BaseModel):
    status: str = "success"
    log_id: int
    classification: ClassificationResult
    reply: ReplyResult


# ═══════════════════════════════════════════════════════════════════════════
# Evaluation Schemas
# ═══════════════════════════════════════════════════════════════════════════

class QualityScore(BaseModel):
    """Per-dimension quality score for a generated reply."""
    relevance: int = Field(ge=1, le=5, description="Does it address the email content?")
    tone_match: int = Field(ge=1, le=5, description="Does it match the requested tone?")
    completeness: int = Field(ge=1, le=5, description="Greeting + body + CTA + signature?")
    professionalism: int = Field(ge=1, le=5, description="Appropriate language?")
    actionability: int = Field(ge=1, le=5, description="Is the CTA specific?")

    @property
    def average(self) -> float:
        scores = [self.relevance, self.tone_match, self.completeness,
                  self.professionalism, self.actionability]
        return round(sum(scores) / len(scores), 2)
