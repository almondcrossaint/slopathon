"""Unit tests for Section_Summarizer module.

Requirements: 3.3, 3.4
"""
import io
import json
from unittest.mock import MagicMock

import pytest

from backend.modules.section_summarizer import summarize_section


def make_response(text: str) -> dict:
    """Build a fake Bedrock response dict with a file-like body."""
    body = io.BytesIO(json.dumps({"content": [{"text": text}]}).encode())
    return {"body": body}


CHUNK = {"heading": "Risk Factors", "content": "The company faces several risks."}


def test_retry_once_on_failure_then_succeed():
    """Bedrock fails on the first call but succeeds on the second; should return the summary.

    Validates: Requirements 3.3
    """
    mock_client = MagicMock()
    mock_client.invoke_model.side_effect = [
        Exception("transient error"),
        make_response("Summarized risk factors."),
    ]

    result = summarize_section(CHUNK, mock_client)

    assert result == {"heading": "Risk Factors", "summary": "Summarized risk factors."}
    assert mock_client.invoke_model.call_count == 2


def test_unavailable_after_two_failures():
    """Bedrock fails on both attempts; should return the unavailable marker.

    Validates: Requirements 3.4
    """
    mock_client = MagicMock()
    mock_client.invoke_model.side_effect = [
        Exception("first failure"),
        Exception("second failure"),
    ]

    result = summarize_section(CHUNK, mock_client)

    assert result == {"heading": "Risk Factors", "summary": "[Section unavailable]"}
    assert mock_client.invoke_model.call_count == 2
