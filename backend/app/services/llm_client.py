"""
LLM Client — Centralised OpenAI interface with production-grade resilience.

Features:
  • Exponential-backoff retry with jitter (configurable attempts & backoff)
  • Automatic JSON mode via response_format
  • Pydantic schema validation on every LLM response
  • Structured logging with token usage tracking
  • Graceful handling of rate-limits, timeouts, and malformed output
"""

from __future__ import annotations

import json
import logging
import random
import time
from typing import Any, Dict, Optional, Type, TypeVar

from openai import OpenAI, APITimeoutError, RateLimitError, APIError
from pydantic import BaseModel, ValidationError

from ..config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


# ═══════════════════════════════════════════════════════════════════════════
# Retry Engine
# ═══════════════════════════════════════════════════════════════════════════

class LLMRetryExhausted(Exception):
    """Raised when all retry attempts are exhausted."""
    pass


def _sleep_with_jitter(attempt: int, backoff: float) -> None:
    """
    Sleep for exponential-backoff duration with random jitter.

    Formula:  base_delay = backoff^attempt  +  random(0, 1)
    This prevents thundering-herd on rate-limited APIs.
    """
    delay = (backoff ** attempt) + random.uniform(0, 1)
    logger.info("Retry attempt %d — sleeping %.2fs before next call.", attempt, delay)
    time.sleep(delay)


# ═══════════════════════════════════════════════════════════════════════════
# Core LLM Call
# ═══════════════════════════════════════════════════════════════════════════

def call_llm(
    messages: list[Dict[str, str]],
    response_model: Type[T],
    temperature: float = 0.3,
    max_tokens: int = 500,
    max_retries: Optional[int] = None,
    retry_backoff: Optional[float] = None,
) -> T:
    """
    Call the OpenAI API with structured JSON output and retry logic.

    Args:
        messages:       Chat messages (system + user).
        response_model: Pydantic model class to validate the response against.
        temperature:    Sampling temperature.
        max_tokens:     Maximum tokens in the completion.
        max_retries:    Override for settings.LLM_MAX_RETRIES.
        retry_backoff:  Override for settings.LLM_RETRY_BACKOFF.

    Returns:
        A validated instance of `response_model`.

    Raises:
        LLMRetryExhausted: If all retries fail.
        ValidationError:   If the response doesn't match the schema after retries.
    """
    retries = max_retries or settings.LLM_MAX_RETRIES
    backoff = retry_backoff or settings.LLM_RETRY_BACKOFF

    client = OpenAI(
        base_url=settings.OPENAI_BASE_URL,
        api_key=settings.OPENAI_API_KEY,
        timeout=settings.LLM_TIMEOUT,
    )

    last_error: Optional[Exception] = None

    for attempt in range(1, retries + 1):
        try:
            logger.debug(
                "LLM call attempt %d/%d — model=%s temp=%.2f max_tokens=%d",
                attempt, retries, settings.OPENAI_MODEL, temperature, max_tokens,
            )

            response = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},  # Force JSON output
            )

            # ── Extract & log usage ──────────────────────────────────────
            usage = response.usage
            if usage:
                logger.info(
                    "LLM tokens — prompt: %d, completion: %d, total: %d",
                    usage.prompt_tokens, usage.completion_tokens, usage.total_tokens,
                )

            raw_content = response.choices[0].message.content.strip()
            logger.debug("LLM raw response: %s", raw_content[:500])

            # ── Parse JSON ───────────────────────────────────────────────
            parsed = _safe_parse_json(raw_content)

            # ── Validate against Pydantic model ──────────────────────────
            result = response_model.model_validate(parsed)
            logger.info("LLM response validated as %s on attempt %d.", response_model.__name__, attempt)
            return result

        except (RateLimitError, APITimeoutError) as exc:
            # Retriable API errors — back off and try again
            last_error = exc
            logger.warning(
                "LLM API error on attempt %d/%d: %s: %s",
                attempt, retries, type(exc).__name__, exc,
            )
            if attempt < retries:
                _sleep_with_jitter(attempt, backoff)

        except APIError as exc:
            # Other OpenAI API errors (5xx, etc.)
            last_error = exc
            logger.error(
                "LLM API error on attempt %d/%d: %s: %s",
                attempt, retries, type(exc).__name__, exc,
            )
            if attempt < retries:
                _sleep_with_jitter(attempt, backoff)

        except (json.JSONDecodeError, ValidationError) as exc:
            # Malformed output — retry with a hope for better output
            last_error = exc
            logger.warning(
                "LLM output parse/validation error on attempt %d/%d: %s",
                attempt, retries, exc,
            )
            if attempt < retries:
                _sleep_with_jitter(attempt, backoff)

        except Exception as exc:
            # Unexpected error — log and retry
            last_error = exc
            logger.error(
                "Unexpected error on LLM attempt %d/%d: %s: %s",
                attempt, retries, type(exc).__name__, exc,
            )
            if attempt < retries:
                _sleep_with_jitter(attempt, backoff)

    raise LLMRetryExhausted(
        f"All {retries} LLM attempts exhausted. Last error: {last_error}"
    )


# ═══════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════

def _safe_parse_json(raw: str) -> Dict[str, Any]:
    """
    Parse a JSON string, stripping markdown fences if the model wraps them.
    """
    text = raw.strip()

    # Strip ```json ... ``` fences
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first line (```json) and last line (```)
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    return json.loads(text)


def is_llm_available() -> bool:
    """Check if a valid OpenAI API key is configured."""
    key = settings.OPENAI_API_KEY
    return bool(key) and not key.startswith("sk-your")
