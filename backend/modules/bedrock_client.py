"""Thin wrapper around Amazon Bedrock's invoke_model API."""

import json

MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"


def invoke_bedrock(client, prompt: str, max_tokens: int = 2048) -> str:
    """Send a prompt to Bedrock and return the text response."""
    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    })
    response = client.invoke_model(modelId=MODEL_ID, body=body)
    response_body = json.loads(response["body"].read())
    return response_body["content"][0]["text"]
