#!/usr/bin/env python3
"""
Evaluation Script — Classification Accuracy & Response Quality
================================================================
Evaluates the AI Email Reply Agent against the test_emails.json dataset.

Metrics:
  1. Classification accuracy (predicted vs expected intent)
  2. Confusion matrix
  3. Response quality rubric: relevance, tone_match, completeness,
     professionalism, actionability (each scored 1-5)

Usage:
    # Against a running server (default http://localhost:8000):
    python evaluate.py

    # Custom server URL:
    python evaluate.py --url http://staging.example.com:8000

    # Save JSON report:
    python evaluate.py --output report.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

import requests

# ═══════════════════════════════════════════════════════════════════════════
# Configuration
# ═══════════════════════════════════════════════════════════════════════════

DEFAULT_URL = "http://localhost:8000"
TEST_EMAILS_PATH = Path(__file__).parent / "app" / "test_emails.json"
TONE = "formal"


# ═══════════════════════════════════════════════════════════════════════════
# Quality Rubric (heuristic scoring — no LLM needed)
# ═══════════════════════════════════════════════════════════════════════════

def score_reply_quality(reply: dict, intent: str, tone: str = "formal") -> Dict[str, int]:
    """
    Score a generated reply across 5 quality dimensions (1-5 each).

    Uses heuristic checks so the evaluation can run without an LLM.
    """
    full_reply = reply.get("full_reply", "")
    greeting = reply.get("greeting", "")
    body = reply.get("body", "")
    cta = reply.get("call_to_action", "")
    signature = reply.get("signature", "")
    suggested_subject = reply.get("suggested_subject", "")

    scores = {}

    # ── 1. Relevance (does the reply address something?) ──────────────
    relevance = 3  # Base
    if len(body) > 50:
        relevance += 1
    if len(body) > 150:
        relevance += 1
    if len(body) < 20:
        relevance = max(1, relevance - 2)
    scores["relevance"] = min(5, relevance)

    # ── 2. Tone match ─────────────────────────────────────────────────
    tone_score = 3
    lower = full_reply.lower()
    if tone == "formal":
        if any(w in lower for w in ["dear", "sincerely", "regards", "appreciate", "pleased"]):
            tone_score += 1
        if "!" not in full_reply:
            tone_score += 1
        if any(w in lower for w in ["hey", "yo", "sup", "btw"]):
            tone_score -= 2
    elif tone == "friendly":
        if any(w in lower for w in ["hi", "hey", "thanks", "!", "love to", "great"]):
            tone_score += 1
        if "!" in full_reply:
            tone_score += 1
    elif tone == "concise":
        if len(full_reply) < 300:
            tone_score += 1
        if len(full_reply) < 150:
            tone_score += 1
        if len(full_reply) > 500:
            tone_score -= 2
    scores["tone_match"] = max(1, min(5, tone_score))

    # ── 3. Completeness (all parts present?) ──────────────────────────
    completeness = 1
    if greeting:
        completeness += 1
    if body and len(body) > 10:
        completeness += 1
    if cta and len(cta) > 5:
        completeness += 1
    if signature:
        completeness += 1
    scores["completeness"] = min(5, completeness)

    # ── 4. Professionalism ────────────────────────────────────────────
    professionalism = 4  # Base: assume professional unless red flags
    bad_phrases = ["lol", "omg", "wtf", "gonna", "wanna", "u ", "ur ", "thx"]
    for bp in bad_phrases:
        if bp in lower:
            professionalism -= 1
    filler_phrases = [
        "i hope this email finds you well",
        "per our previous conversation",
        "please do not hesitate",
    ]
    for fp in filler_phrases:
        if fp in lower:
            professionalism -= 1
    scores["professionalism"] = max(1, min(5, professionalism))

    # ── 5. Actionability (is the CTA specific?) ──────────────────────
    actionability = 2
    if cta:
        actionability += 1
        # Check for specificity markers
        if any(w in cta.lower() for w in ["schedule", "call", "send", "share", "confirm",
                                           "follow up", "update", "review", "let me know"]):
            actionability += 1
        if any(w in cta.lower() for w in ["this week", "within", "by", "tomorrow",
                                           "24 hours", "monday", "tuesday", "wednesday",
                                           "thursday", "friday"]):
            actionability += 1
    if intent == "spam":
        actionability = 5  # N/A for spam — auto-pass
    scores["actionability"] = min(5, actionability)

    return scores


# ═══════════════════════════════════════════════════════════════════════════
# Evaluation Runner
# ═══════════════════════════════════════════════════════════════════════════

def run_evaluation(base_url: str) -> Dict:
    """
    Run the full evaluation suite against a running server.
    Returns structured results dict.
    """
    # Load test emails
    with open(TEST_EMAILS_PATH, "r") as f:
        data = json.load(f)
    emails = data.get("emails", data) if isinstance(data, dict) else data

    results = {
        "total": len(emails),
        "correct": 0,
        "incorrect": 0,
        "errors": 0,
        "accuracy": 0.0,
        "confusion_matrix": defaultdict(lambda: defaultdict(int)),
        "quality_scores": [],
        "avg_quality": {},
        "per_intent_accuracy": defaultdict(lambda: {"correct": 0, "total": 0}),
        "details": [],
    }

    print(f"\n{'='*70}")
    print(f"  AI Email Reply Agent — Evaluation Report")
    print(f"  Server: {base_url}")
    print(f"  Test emails: {len(emails)}")
    print(f"{'='*70}\n")

    for i, email in enumerate(emails):
        email_text = email.get("raw_email", email.get("email_text", ""))
        expected_intent = email.get("expected_intent", "other")
        subject = email.get("subject", "")

        print(f"[{i+1:2d}/{len(emails)}] {subject[:50]:<50s} ", end="", flush=True)

        try:
            resp = requests.post(
                f"{base_url}/api/process",
                json={"email_text": email_text, "tone": TONE},
                timeout=30,
            )
            resp.raise_for_status()
            result = resp.json()

            predicted = result["classification"]["intent"]
            confidence = result["classification"]["confidence"]
            classifier = result["classification"].get("classifier", "unknown")

            # Classification accuracy
            is_correct = predicted == expected_intent
            if is_correct:
                results["correct"] += 1
                symbol = "✅"
            else:
                results["incorrect"] += 1
                symbol = "❌"

            # Confusion matrix
            results["confusion_matrix"][expected_intent][predicted] += 1

            # Per-intent accuracy
            results["per_intent_accuracy"][expected_intent]["total"] += 1
            if is_correct:
                results["per_intent_accuracy"][expected_intent]["correct"] += 1

            # Quality scoring
            quality = score_reply_quality(result.get("reply", {}), predicted, TONE)
            avg = round(sum(quality.values()) / len(quality), 2)
            results["quality_scores"].append(quality)

            print(f"{symbol} {predicted:<20s} (exp: {expected_intent:<20s}) conf={confidence:.0%} qual={avg}/5 [{classifier}]")

            results["details"].append({
                "index": i + 1,
                "subject": subject,
                "expected": expected_intent,
                "predicted": predicted,
                "correct": is_correct,
                "confidence": confidence,
                "classifier": classifier,
                "quality": quality,
                "quality_avg": avg,
            })

        except Exception as exc:
            results["errors"] += 1
            print(f"💥 ERROR: {exc}")
            results["details"].append({
                "index": i + 1,
                "subject": subject,
                "expected": expected_intent,
                "predicted": None,
                "correct": False,
                "error": str(exc),
            })

        # Small delay to avoid overwhelming the server
        time.sleep(0.1)

    # ── Compute aggregates ────────────────────────────────────────────
    evaluated = results["correct"] + results["incorrect"]
    results["accuracy"] = round(results["correct"] / evaluated, 4) if evaluated > 0 else 0.0

    # Average quality across all scored replies
    if results["quality_scores"]:
        all_dims = ["relevance", "tone_match", "completeness", "professionalism", "actionability"]
        for dim in all_dims:
            vals = [q[dim] for q in results["quality_scores"]]
            results["avg_quality"][dim] = round(sum(vals) / len(vals), 2)
        overall = sum(results["avg_quality"].values()) / len(results["avg_quality"])
        results["avg_quality"]["overall"] = round(overall, 2)

    # Print summary
    _print_summary(results)

    # Convert defaultdicts to regular dicts for serialisation
    results["confusion_matrix"] = {k: dict(v) for k, v in results["confusion_matrix"].items()}
    results["per_intent_accuracy"] = dict(results["per_intent_accuracy"])

    return results


def _print_summary(results: Dict):
    """Pretty-print the evaluation summary to stdout."""
    print(f"\n{'='*70}")
    print(f"  CLASSIFICATION RESULTS")
    print(f"{'='*70}")
    print(f"  Accuracy:   {results['accuracy']:.1%} ({results['correct']}/{results['correct']+results['incorrect']})")
    print(f"  Errors:     {results['errors']}")

    # Per-intent accuracy
    print(f"\n{'─'*70}")
    print(f"  {'Intent':<22s} {'Correct':>8s} {'Total':>8s} {'Accuracy':>10s}")
    print(f"  {'─'*50}")
    for intent, stats in sorted(results["per_intent_accuracy"].items()):
        acc = stats["correct"] / stats["total"] if stats["total"] > 0 else 0
        print(f"  {intent:<22s} {stats['correct']:>8d} {stats['total']:>8d} {acc:>10.0%}")

    # Confusion matrix
    all_intents = sorted(set(
        list(results["confusion_matrix"].keys()) +
        [p for row in results["confusion_matrix"].values() for p in row]
    ))
    print(f"\n{'─'*70}")
    print(f"  Confusion Matrix (rows=expected, cols=predicted)")
    print(f"  {'':>18s}", end="")
    abbrevs = {
        "job_inquiry": "JOB", "meeting_request": "MTG", "support_request": "SUP",
        "sales": "SAL", "spam": "SPM", "other": "OTH",
    }
    for col in all_intents:
        print(f" {abbrevs.get(col, col[:3]):>5s}", end="")
    print()
    for row in all_intents:
        print(f"  {abbrevs.get(row, row[:3]):>18s}", end="")
        for col in all_intents:
            val = results["confusion_matrix"].get(row, {}).get(col, 0)
            print(f" {val:>5d}", end="")
        print()

    # Quality scores
    if results["avg_quality"]:
        print(f"\n{'='*70}")
        print(f"  RESPONSE QUALITY (1-5 scale)")
        print(f"{'='*70}")
        for dim, score in results["avg_quality"].items():
            bar = "█" * int(score) + "░" * (5 - int(score))
            print(f"  {dim:<20s} {bar} {score:.2f}/5")


# ═══════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Evaluate the AI Email Reply Agent")
    parser.add_argument("--url", default=DEFAULT_URL, help="Server base URL")
    parser.add_argument("--output", "-o", default="", help="Save JSON report to file")
    args = parser.parse_args()

    results = run_evaluation(args.url)

    if args.output:
        with open(args.output, "w") as f:
            json.dump(results, f, indent=2, default=str)
        print(f"\n📄 Report saved to: {args.output}")

    # Exit with non-zero if accuracy < 70%
    sys.exit(0 if results["accuracy"] >= 0.7 else 1)


if __name__ == "__main__":
    main()
