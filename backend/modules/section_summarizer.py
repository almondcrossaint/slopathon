import json

SECTION_PROMPT = (
    "Summarize this section in 4 lines. "
    "Extract explicit risks, opportunities, and financial numbers.\n\n{content}"
)

MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"


def _invoke(bedrock_client, prompt: str) -> str:
    """Invoke Bedrock and return the response text."""
    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 512,
        "messages": [{"role": "user", "content": prompt}],
    })
    response = bedrock_client.invoke_model(modelId=MODEL_ID, body=body)
    response_body = json.loads(response["body"].read())
    return response_body["content"][0]["text"]


def summarize_section(chunk: dict, bedrock_client) -> dict:
    """
    Call Bedrock with SECTION_PROMPT for a single chunk.
    Retries once on failure. Returns { "heading": str, "summary": str } or marks unavailable.
    """
    prompt = SECTION_PROMPT.format(content=chunk["content"])
    heading = chunk["heading"]

    for attempt in range(2):
        try:
            summary = _invoke(bedrock_client, prompt)
            return {"heading": heading, "summary": summary}
        except Exception:
            if attempt == 1:
                return {"heading": heading, "summary": "[Section unavailable]"}
