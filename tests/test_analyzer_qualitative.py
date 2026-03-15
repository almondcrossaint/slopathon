"""Tests for qualitative summarization functions in analyzer.py."""

from __future__ import annotations

import pytest

from financial_analysis_tool.analyzer import _extract_risk_factors, _summarize_mda


# --- _summarize_mda ---

def test_summarize_mda_none():
    assert _summarize_mda(None) is None


def test_summarize_mda_short():
    text = "Revenue grew significantly this year."
    assert _summarize_mda(text) == text


def test_summarize_mda_exactly_500_words():
    text = " ".join(["word"] * 500)
    result = _summarize_mda(text)
    assert result == text
    assert not result.endswith("...")


def test_summarize_mda_over_500_words():
    text = " ".join(["word"] * 600)
    result = _summarize_mda(text)
    assert result is not None
    assert result.endswith("...")
    assert len(result.split()) <= 501  # 500 words + "..."


def test_summarize_mda_truncates_to_first_500():
    words = [str(i) for i in range(600)]
    text = " ".join(words)
    result = _summarize_mda(text)
    assert result is not None
    # First 500 words should be 0..499
    body = result[:-3]  # strip "..."
    result_words = body.split()
    assert result_words == words[:500]


# --- _extract_risk_factors ---

def test_extract_risk_factors_none():
    assert _extract_risk_factors(None) == []


def test_extract_risk_factors_empty():
    assert _extract_risk_factors("") == []


def test_extract_risk_factors_numbered():
    text = "1. Market risk\n2. Credit risk\n3. Liquidity risk\n4. Operational risk\n5. Regulatory risk\n6. Cyber risk"
    result = _extract_risk_factors(text)
    assert len(result) == 5
    assert result[0] == "Market risk"
    assert result[4] == "Regulatory risk"


def test_extract_risk_factors_bullets():
    text = "• Market risk\n• Credit risk\n• Liquidity risk\n• Operational risk\n• Regulatory risk\n• Cyber risk"
    result = _extract_risk_factors(text)
    assert len(result) == 5


def test_extract_risk_factors_dash_bullets():
    text = "- Market risk\n- Credit risk\n- Liquidity risk\n- Operational risk\n- Regulatory risk"
    result = _extract_risk_factors(text)
    assert len(result) == 5
    assert result[0] == "Market risk"


def test_extract_risk_factors_unstructured_paragraphs():
    paragraphs = [f"Risk paragraph {i}" for i in range(7)]
    text = "\n\n".join(paragraphs)
    result = _extract_risk_factors(text)
    assert len(result) == 5
    assert result[0] == "Risk paragraph 0"


def test_extract_risk_factors_fewer_than_5():
    text = "1. Only one risk"
    result = _extract_risk_factors(text)
    assert result == ["Only one risk"]


def test_extract_risk_factors_strips_whitespace():
    text = "1.   Market risk with spaces   \n2.  Credit risk  "
    result = _extract_risk_factors(text)
    assert result[0] == "Market risk with spaces"
    assert result[1] == "Credit risk"


def test_extract_risk_factors_multiline_item():
    text = "1. Market risk\n   This includes volatility.\n2. Credit risk"
    result = _extract_risk_factors(text)
    assert len(result) == 2
    assert "Market risk" in result[0]
    assert "volatility" in result[0]
