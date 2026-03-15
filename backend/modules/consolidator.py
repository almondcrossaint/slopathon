import dataclasses
import json
from datetime import datetime, timezone

from backend.modules.models import Analysis

CONSOLIDATION_PROMPT = (
    "Given these section summaries, return a JSON with the following fields: "
    "overview (string), strengths (list of strings), risks (list of strings), "
    "red_flags (list of strings), credibility_score (integer 1-10), "
    "credibility_reason (string). "
    "Evaluate whether management's narrative aligns with reported financial data "
    "when computing credibility_score. "
    "If credibility_score is below 5, credibility_reason must explicitly describe "
    "the specific discrepancy.\n\nSection summaries:\n{summaries}"
)

MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"


def _invoke(bedrock_client, prompt: str) -> str:
    """Invoke Bedrock and return the response text."""
    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": prompt}],
    })
    response = bedrock_client.invoke_model(modelId=MODEL_ID, body=body)
    response_body = json.loads(response["body"].read())
    return response_body["content"][0]["text"]


def consolidate(summaries: list[dict], company_name: str, year: str, bedrock_client) -> dict:
    """
    Call Bedrock with CONSOLIDATION_PROMPT.
    Retries once with explicit JSON schema instruction if response cannot be parsed.
    Returns a validated Analysis dict.
    """
    summaries_json = json.dumps(summaries)
    prompt = CONSOLIDATION_PROMPT.format(summaries=summaries_json)

    raw = _invoke(bedrock_client, prompt)

    parsed = None
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        retry_prompt = prompt + "\nReturn ONLY valid JSON, no markdown, no explanation."
        raw = _invoke(bedrock_client, retry_prompt)
        parsed = json.loads(raw)

    # Validate and clamp credibility_score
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
