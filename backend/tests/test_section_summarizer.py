"""Unit tests for section_summarizer module (Vertex AI).

Requirements: 3.3, 3.4
"""
from unittest.mock import MagicMock, patch

import pytest

from backend.modules.section_summarizer import summarize_section

CHUNK = {"heading": "Risk Factors", "content": "Supply chain disruptions may impact revenue."}


@patch("backend.modules.section_summarizer.vertexai.init")
@patch("backend.modules.section_summarizer.GenerativeModel")
def test_retry_once_on_failure_then_succeed(mock_model_cls, mock_init):
    """Should retry once on failure and return summary on second attempt. Requirements: 3.3"""
    mock_model = MagicMock()
    mock_model_cls.return_value = mock_model

    fail_response = MagicMock()
    fail_response.text = None
    fail_response.text  # access to trigger AttributeError on first call

    success_response = MagicMock()
    success_response.text = "Supply chain risks identified."

    mock_model.generate_content.side_effect = [Exception("timeout"), success_response]

    result = summarize_section(CHUNK, project="test-project")

    assert result["heading"] == "Risk Factors"
    assert result["summary"] == "Supply chain risks identified."
    assert mock_model.generate_content.call_count == 2


@patch("backend.modules.section_summarizer.vertexai.init")
@patch("backend.modules.section_summarizer.GenerativeModel")
def test_unavailable_after_two_failures(mock_model_cls, mock_init):
    """Should mark section unavailable after two consecutive failures. Requirements: 3.4"""
    mock_model = MagicMock()
    mock_model_cls.return_value = mock_model
    mock_model.generate_content.side_effect = Exception("service unavailable")

    result = summarize_section(CHUNK, project="test-project")

    assert result["heading"] == "Risk Factors"
    assert result["summary"] == "[Section unavailable]"
    assert mock_model.generate_content.call_count == 2
