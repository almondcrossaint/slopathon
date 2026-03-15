import dataclasses
import json
from datetime import datetime, timezone

import vertexai
from vertexai.generative_models import GenerativeModel

from backend.modules.models import Analysis

CONSOLIDATION_PROMPT = (
    "Given these section summaries, return a JSON object with the following fields: "
    "overview (string), strengths (list of strings), risks (list of strings), "
    "red_flags (list of strings), credibility_score (integer 1-10), "
    "credibility_reason (string). "
    "Evaluate whether management's narrative aligns with reported financial data "
    "when computing credibility_score. "
    "If credibility_score is below 5, credibility_reason must explicitly describe "
    "the specific discrepancy. "
    "Return ONLY valid JSON, no markdown, no explanation.\n\nSection summaries:\n{summaries}"
)

MODEL_NAME = "gemini-1.5-flash"


def _invoke(project: str, location: str, prompt: str) -> str:
    """Call Vertex AI Gemini and return the response text."""
    vertexai.init(project=project, location=location)
    model = GenerativeModel(MODEL_NAME)
    response = model.generate_content(prompt)
    return response.text


def consolidate(
    summaries: list[dict],
    company_name: str,
    year: str,
    project: str,
    location: str = "us-central1",
) -> dict:
    """
    Call Vertex AI with CONSOLIDATION_PROMPT.
    Retries once with explicit JSON schema instruction if response cannot be parsed.
    Returns a validated Analysis dict.
    """
    summaries_json = json.dumps(summaries)
    prompt = CONSOLIDATION_PROMPT.format(summaries=summaries_json)

    raw = _invoke(project, location, prompt)

    # Strip markdown code fences if present
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    parsed = None
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        retry_prompt = prompt + "\nReturn ONLY valid JSON with no markdown fences."
        raw2 = _invoke(project, location, retry_prompt)
        raw2 = raw2.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        parsed = json.loads(raw2)

    score = parsed.get("credibility_score")
    if not isinstance(score, int):
        score = int(score)
    if not (1 <= score <= 10):
        raise ValueError(f"credibility_score {score} is out of range [1, 10]")

    reason = parsed.get("credibility_reason", "")
    if score < 5 and not reason:
        reason = "No discrepancy reason provided."

    analysis = Analysis(
        company_name=company_name,
        year=year,
        overview=parsed.get("overview", ""),
        strengths=parsed.get("strengths", []),
        risks=parsed.get("risks", []),
        red_flags=parsed.get("red_flags", []),
        credibility_score=score,
        credibility_reason=reason,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    return dataclasses.asdict(analysis)
