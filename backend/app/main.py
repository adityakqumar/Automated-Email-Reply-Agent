"""
AI Automated Email Reply Agent — FastAPI Application (Production)
==================================================================
All routes return typed Pydantic response models.
Includes global error handling, request-ID tracing, and structured
JSON responses across the board.

Run with:
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from .config import settings
from .database import init_db, get_db
from .schemas import (
    ClassifyRequest,
    GenerateReplyRequest,
    ProcessRequest,
    ApproveRequest,
    RegenerateRequest,
    FeedbackRequest,
    ClassifyResponse,
    GenerateReplyResponse,
    ProcessResponse,
    ApproveResponse,
    RegenerateResponse,
    HistoryResponse,
    FeedbackResponse,
    TestEmailsResponse,
    HealthResponse,
    ErrorResponse,
    ParsedEmail,
    ClassificationResult,
    ReplyResult,
)
from .services.email_parser import parse_email
from .services.intent_classifier import classify_intent
from .services.reply_generator import generate_reply
from .services.memory_manager import (
    store_email_log,
    update_email_log,
    get_email_log,
    get_all_logs,
    get_similar_context,
)

# ── Logging ───────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ── App ───────────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered email reply agent with intent classification, structured JSON outputs, retry logic, and human-in-the-loop approval.",
    version="2.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ═══════════════════════════════════════════════════════════════════════════
# Middleware — Request-ID tracing
# ═══════════════════════════════════════════════════════════════════════════

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Inject a unique X-Request-ID header for every request."""
    request_id = str(uuid.uuid4())[:8]
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# ═══════════════════════════════════════════════════════════════════════════
# Global Exception Handler
# ═══════════════════════════════════════════════════════════════════════════

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Return a structured error for any unhandled exception."""
    request_id = getattr(request.state, "request_id", "unknown")
    logger.error("Unhandled exception [%s]: %s", request_id, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            message=f"Internal server error: {type(exc).__name__}",
            request_id=request_id,
        ).model_dump(),
    )


# ═══════════════════════════════════════════════════════════════════════════
# Startup
# ═══════════════════════════════════════════════════════════════════════════

@app.on_event("startup")
def on_startup():
    """Create DB tables on first run."""
    init_db()
    logger.info("Database initialised. %s v2.0.0 is ready.", settings.APP_NAME)


# ═══════════════════════════════════════════════════════════════════════════
# Health
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/", response_model=HealthResponse)
def root():
    return HealthResponse(message=f"{settings.APP_NAME} is running.", version="2.0.0")


# ═══════════════════════════════════════════════════════════════════════════
# Classify
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/classify", response_model=ClassifyResponse)
def classify_email(req: ClassifyRequest, db: Session = Depends(get_db)):
    """Parse the email, run spam detection, and classify intent."""
    parsed_dict = parse_email(req.email_text)
    parsed = ParsedEmail(**parsed_dict)

    classification = classify_intent(
        body=parsed.body,
        subject=parsed.subject,
        sender=parsed.sender,
    )

    # Override intent if rule-based spam was detected
    if parsed.is_spam_rule and classification.intent != "spam":
        classification = classification.model_copy(update={
            "intent": "spam",
            "reasoning": f"Rule-based spam override (matched keywords: {parsed.spam_keywords_matched}). Original: {classification.reasoning}",
        })

    return ClassifyResponse(parsed=parsed, classification=classification)


# ═══════════════════════════════════════════════════════════════════════════
# Generate Reply
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/generate-reply", response_model=GenerateReplyResponse)
def generate_reply_endpoint(req: GenerateReplyRequest, db: Session = Depends(get_db)):
    """Generate a reply draft for a given email and intent."""
    parsed_dict = parse_email(req.email_text)
    context = get_similar_context(db, req.intent, parsed_dict.get("sender", ""))

    reply = generate_reply(
        body=parsed_dict["body"],
        intent=req.intent,
        tone=req.tone.value,
        subject=parsed_dict.get("subject", ""),
        sender=parsed_dict.get("sender", ""),
        context=context,
    )

    return GenerateReplyResponse(reply=reply)


# ═══════════════════════════════════════════════════════════════════════════
# Full Pipeline — classify + generate in one call
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/process", response_model=ProcessResponse)
def process_email(req: ProcessRequest, db: Session = Depends(get_db)):
    """
    Full pipeline: parse → classify → generate reply → store log.
    Returns everything the frontend needs in a single response.
    """
    # 1. Parse
    parsed_dict = parse_email(req.email_text)
    parsed = ParsedEmail(**parsed_dict)

    # 2. Classify
    classification = classify_intent(
        body=parsed.body,
        subject=parsed.subject,
        sender=parsed.sender,
    )

    # Spam override
    if parsed.is_spam_rule and classification.intent != "spam":
        classification = classification.model_copy(update={
            "intent": "spam",
            "reasoning": f"Rule-based spam override (keywords: {parsed.spam_keywords_matched}). Original: {classification.reasoning}",
        })

    # 3. Retrieve context
    context = get_similar_context(db, classification.intent, parsed.sender)

    # 4. Generate reply
    reply = generate_reply(
        body=parsed.body,
        intent=classification.intent,
        tone=req.tone.value,
        subject=parsed.subject,
        sender=parsed.sender,
        context=context,
    )

    # 5. Store
    log = store_email_log(
        db=db,
        original_email=req.email_text,
        sender=parsed.sender,
        subject=parsed.subject,
        intent=classification.intent,
        confidence=classification.confidence,
        classification_reasoning=classification.reasoning,
        generated_reply=reply.full_reply,
        suggested_subject=reply.suggested_subject,
        tone=req.tone.value,
        status="draft_generated",
        is_spam_rule=parsed.is_spam_rule,
    )

    return ProcessResponse(
        log_id=log.id,
        parsed=parsed,
        classification=classification,
        reply=reply,
    )


# ═══════════════════════════════════════════════════════════════════════════
# Approve
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/approve", response_model=ApproveResponse)
def approve_reply(req: ApproveRequest, db: Session = Depends(get_db)):
    """Approve (and optionally edit) the generated reply."""
    log = update_email_log(db, req.log_id, approved_reply=req.approved_reply, status="approved")
    if not log:
        raise HTTPException(status_code=404, detail=f"Email log {req.log_id} not found.")
    return ApproveResponse(message="Reply approved successfully!", log=log.to_dict())


# ═══════════════════════════════════════════════════════════════════════════
# Regenerate
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/regenerate", response_model=RegenerateResponse)
def regenerate_reply(req: RegenerateRequest, db: Session = Depends(get_db)):
    """Re-generate the reply with a different tone or feedback."""
    existing = get_email_log(db, req.log_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Email log {req.log_id} not found.")

    context = get_similar_context(db, existing["intent"], existing.get("sender", ""))

    reply = generate_reply(
        body=existing.get("original_email", ""),
        intent=existing["intent"],
        tone=req.tone.value,
        subject=existing.get("subject", ""),
        sender=existing.get("sender", ""),
        context=context,
    )

    update_email_log(
        db, req.log_id,
        generated_reply=reply.full_reply,
        suggested_subject=reply.suggested_subject,
        tone=req.tone.value,
        status="draft_generated",
    )

    return RegenerateResponse(reply=reply)


# ═══════════════════════════════════════════════════════════════════════════
# History
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/api/history", response_model=HistoryResponse)
def get_history(limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    """Retrieve past email logs with pagination."""
    logs = get_all_logs(db, limit, offset)
    return HistoryResponse(count=len(logs), logs=logs)


# ═══════════════════════════════════════════════════════════════════════════
# Feedback
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/feedback", response_model=FeedbackResponse)
def submit_feedback(req: FeedbackRequest, db: Session = Depends(get_db)):
    """Submit thumbs-up / thumbs-down feedback."""
    log = update_email_log(db, req.log_id, feedback=req.feedback.value)
    if not log:
        raise HTTPException(status_code=404, detail=f"Email log {req.log_id} not found.")
    return FeedbackResponse(message=f"Feedback '{req.feedback.value}' recorded for log {req.log_id}.")


# ═══════════════════════════════════════════════════════════════════════════
# Test Emails
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/api/test-emails", response_model=TestEmailsResponse)
def get_test_emails():
    """Return the sample test email dataset."""
    test_file = Path(__file__).parent / "test_emails.json"
    try:
        with open(test_file, "r") as f:
            data = json.load(f)
        emails = data.get("emails", data) if isinstance(data, dict) else data
        return TestEmailsResponse(count=len(emails), emails=emails)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="test_emails.json not found.")
