"""Tests for financial_analysis_tool.extractor."""

import pytest
from financial_analysis_tool.extractor import extract
from financial_analysis_tool.models import PageContent, StructuredDocument


def _doc(raw_text: str) -> StructuredDocument:
    return StructuredDocument(
        source="test.pdf",
        company_name="Acme Corp",
        fiscal_year=2023,
        pages=[PageContent(page_number=1, text=raw_text, tables=[])],
        raw_text=raw_text,
    )


# --- Income statement ---

def test_revenue_extracted():
    result = extract(_doc("Total Revenue: $5,000 million"))
    assert result.revenue.available
    assert result.revenue.value == 5_000_000_000.0


def test_net_revenue_extracted():
    result = extract(_doc("Net Revenue 1,200"))
    assert result.revenue.available
    assert result.revenue.value == 1200.0


def test_gross_profit_extracted():
    result = extract(_doc("Gross Profit: 800 million"))
    assert result.gross_profit.available
    assert result.gross_profit.value == 800_000_000.0


def test_operating_income_extracted():
    result = extract(_doc("Operating Income 300"))
    assert result.operating_income.available
    assert result.operating_income.value == 300.0


def test_income_from_operations_extracted():
    result = extract(_doc("Income from Operations: 450"))
    assert result.operating_income.available
    assert result.operating_income.value == 450.0


def test_net_income_extracted():
    result = extract(_doc("Net Income: 200 million"))
    assert result.net_income.available
    assert result.net_income.value == 200_000_000.0


def test_net_earnings_extracted():
    result = extract(_doc("Net Earnings 150"))
    assert result.net_income.available
    assert result.net_income.value == 150.0


# --- Balance sheet ---

def test_total_assets_extracted():
    result = extract(_doc("Total Assets: 10,000"))
    assert result.total_assets.available
    assert result.total_assets.value == 10_000.0


def test_total_liabilities_extracted():
    result = extract(_doc("Total Liabilities 6,000"))
    assert result.total_liabilities.available
    assert result.total_liabilities.value == 6_000.0


def test_shareholders_equity_extracted():
    result = extract(_doc("Shareholders' Equity: 4,000"))
    assert result.shareholders_equity.available
    assert result.shareholders_equity.value == 4_000.0


def test_stockholders_equity_extracted():
    result = extract(_doc("Stockholders' Equity 3,500"))
    assert result.shareholders_equity.available
    assert result.shareholders_equity.value == 3_500.0


def test_total_equity_extracted():
    result = extract(_doc("Total Equity: 2,000"))
    assert result.shareholders_equity.available
    assert result.shareholders_equity.value == 2_000.0


# --- Cash flow ---

def test_operating_cash_flow_extracted():
    result = extract(_doc("Net cash provided by operating activities: 500"))
    assert result.operating_cash_flow.available
    assert result.operating_cash_flow.value == 500.0


def test_investing_cash_flow_extracted():
    result = extract(_doc("Cash used in investing activities (300)"))
    assert result.investing_cash_flow.available
    assert result.investing_cash_flow.value == -300.0


def test_financing_cash_flow_extracted():
    result = extract(_doc("Cash from financing activities: 100"))
    assert result.financing_cash_flow.available
    assert result.financing_cash_flow.value == 100.0


# --- Per-share ---

def test_eps_extracted():
    result = extract(_doc("Earnings per share: 3.45"))
    assert result.eps.available
    assert result.eps.value == pytest.approx(3.45)


def test_basic_eps_extracted():
    result = extract(_doc("Basic EPS: 2.10"))
    assert result.eps.available
    assert result.eps.value == pytest.approx(2.10)


def test_dividends_per_share_extracted():
    result = extract(_doc("Dividends per share: 1.20"))
    assert result.dividends_per_share.available
    assert result.dividends_per_share.value == pytest.approx(1.20)


# --- Qualitative sections ---

def test_mda_text_extracted():
    text = (
        "Management's Discussion and Analysis\n"
        "We had a great year.\n"
        "Risk Factors\n"
        "Some risks here."
    )
    result = extract(_doc(text))
    assert result.mda_text is not None
    assert "great year" in result.mda_text


def test_risk_factors_extracted():
    text = (
        "Management's Discussion and Analysis\n"
        "We had a great year.\n"
        "Risk Factors\n"
        "Market risk is significant."
    )
    result = extract(_doc(text))
    assert result.risk_factors_text is not None
    assert "Market risk" in result.risk_factors_text


# --- Missing metrics ---

def test_missing_metric_marked_unavailable():
    result = extract(_doc("Nothing relevant here."))
    assert not result.revenue.available
    assert result.revenue.value is None
    assert result.revenue.unavailable_reason == "not found in document"


def test_all_missing_metrics_unavailable():
    result = extract(_doc("This document has no financial data."))
    for field in [
        result.revenue, result.gross_profit, result.operating_income, result.net_income,
        result.total_assets, result.total_liabilities, result.shareholders_equity,
        result.operating_cash_flow, result.investing_cash_flow, result.financing_cash_flow,
        result.eps, result.dividends_per_share,
    ]:
        assert not field.available
        assert field.value is None


# --- Metadata pass-through ---

def test_metadata_passed_through():
    doc = _doc("Revenue: 100")
    result = extract(doc)
    assert result.source == "test.pdf"
    assert result.company_name == "Acme Corp"
    assert result.fiscal_year == 2023


# --- Case insensitivity ---

def test_case_insensitive_matching():
    result = extract(_doc("TOTAL REVENUE: 999"))
    assert result.revenue.available
    assert result.revenue.value == 999.0
