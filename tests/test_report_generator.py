"""Unit tests for Report_Generator (to_json, to_markdown, to_comparative_table).

Validates: Requirements 6.1, 6.2, 6.3, 6.5, 8.4
"""

from __future__ import annotations

import json

import pytest

from financial_analysis_tool.models import (
    AnalysisResult,
    ExtractionResult,
    MetricValue,
    RatioValue,
    TrendFlag,
    YoYChange,
)
from financial_analysis_tool.report_generator import (
    to_comparative_table,
    to_json,
    to_markdown,
)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _make_metric(value: float | None = 100.0, available: bool = True) -> MetricValue:
    return MetricValue(
        value=value,
        unit="USD millions",
        available=available,
        unavailable_reason=None if available else "not found",
    )


def _make_ratio(value: float | None = 1.5, computable: bool = True) -> RatioValue:
    return RatioValue(
        value=value,
        computable=computable,
        uncomputable_reason=None if computable else "missing data",
    )


def _make_extraction(source: str = "test.pdf") -> ExtractionResult:
    return ExtractionResult(
        source=source,
        company_name="Acme Corp",
        fiscal_year=2023,
        revenue=_make_metric(500.0),
        gross_profit=_make_metric(200.0),
        operating_income=_make_metric(100.0),
        net_income=_make_metric(80.0),
        total_assets=_make_metric(1000.0),
        total_liabilities=_make_metric(400.0),
        shareholders_equity=_make_metric(600.0),
        operating_cash_flow=_make_metric(90.0),
        investing_cash_flow=_make_metric(-50.0),
        financing_cash_flow=_make_metric(-20.0),
        eps=_make_metric(2.5),
        dividends_per_share=_make_metric(0.5),
        mda_text="Management discussion text.",
        risk_factors_text="Risk factors text.",
    )


def _make_result(
    company_name: str | None = "Acme Corp",
    fiscal_year: int | None = 2023,
    source: str = "test.pdf",
    mda_summary: str | None = "Summary of MD&A.",
    top_risk_factors: list[str] | None = None,
    yoy_changes: list[YoYChange] | None = None,
    trend_flags: list[TrendFlag] | None = None,
) -> AnalysisResult:
    return AnalysisResult(
        company_name=company_name,
        fiscal_year=fiscal_year,
        source=source,
        metrics=_make_extraction(source),
        current_ratio=_make_ratio(1.5),
        quick_ratio=_make_ratio(1.2),
        roe=_make_ratio(0.13),
        roa=_make_ratio(0.08),
        net_profit_margin=_make_ratio(0.16),
        debt_to_equity=_make_ratio(0.67),
        interest_coverage=_make_ratio(5.0),
        yoy_changes=yoy_changes or [],
        trend_flags=trend_flags or [],
        mda_summary=mda_summary,
        top_risk_factors=top_risk_factors if top_risk_factors is not None else ["Risk A", "Risk B"],
        errors=[],
    )


# ---------------------------------------------------------------------------
# to_json tests
# ---------------------------------------------------------------------------

class TestToJson:
    def test_output_is_valid_json(self):
        result = _make_result()
        output = to_json(result)
        # Should not raise
        parsed = json.loads(output)
        assert isinstance(parsed, dict)

    def test_top_level_fields_present(self):
        result = _make_result()
        parsed = json.loads(to_json(result))
        required_fields = [
            "company_name", "fiscal_year", "source", "metrics",
            "current_ratio", "quick_ratio", "roe", "roa",
            "net_profit_margin", "debt_to_equity", "interest_coverage",
            "yoy_changes", "trend_flags", "mda_summary",
            "top_risk_factors", "errors",
        ]
        for field in required_fields:
            assert field in parsed, f"Missing top-level field: {field}"

    def test_metrics_nested_fields_present(self):
        result = _make_result()
        parsed = json.loads(to_json(result))
        metrics = parsed["metrics"]
        metric_fields = [
            "revenue", "gross_profit", "operating_income", "net_income",
            "total_assets", "total_liabilities", "shareholders_equity",
            "operating_cash_flow", "investing_cash_flow", "financing_cash_flow",
            "eps", "dividends_per_share",
        ]
        for field in metric_fields:
            assert field in metrics, f"Missing metrics field: {field}"
            mv = metrics[field]
            assert "value" in mv
            assert "unit" in mv
            assert "available" in mv
            assert "unavailable_reason" in mv

    def test_ratio_value_fields_present(self):
        result = _make_result()
        parsed = json.loads(to_json(result))
        ratio_fields = [
            "current_ratio", "quick_ratio", "roe", "roa",
            "net_profit_margin", "debt_to_equity", "interest_coverage",
        ]
        for field in ratio_fields:
            rv = parsed[field]
            assert "value" in rv, f"Missing 'value' in {field}"
            assert "computable" in rv, f"Missing 'computable' in {field}"
            assert "uncomputable_reason" in rv, f"Missing 'uncomputable_reason' in {field}"


# ---------------------------------------------------------------------------
# to_markdown tests
# ---------------------------------------------------------------------------

class TestToMarkdown:
    def test_contains_financial_metrics_section(self):
        md = to_markdown(_make_result())
        assert "## Financial Metrics" in md

    def test_contains_financial_ratios_section(self):
        md = to_markdown(_make_result())
        assert "## Financial Ratios" in md

    def test_contains_mda_summary_when_present(self):
        md = to_markdown(_make_result(mda_summary="Some summary text."))
        assert "## MD&A Summary" in md

    def test_contains_risk_factors_when_non_empty(self):
        md = to_markdown(_make_result(top_risk_factors=["Risk 1", "Risk 2"]))
        assert "## Risk Factors" in md

    def test_contains_yoy_changes_when_non_empty(self):
        yoy = [YoYChange(metric_name="revenue", from_year=2022, to_year=2023, percentage_change=10.0)]
        md = to_markdown(_make_result(yoy_changes=yoy))
        assert "## Year-over-Year Changes" in md

    def test_contains_trend_flags_when_non_empty(self):
        flags = [TrendFlag(metric_name="revenue", direction="growth", consecutive_years=3)]
        md = to_markdown(_make_result(trend_flags=flags))
        assert "## Trend Flags" in md

    def test_no_mda_summary_section_when_none(self):
        md = to_markdown(_make_result(mda_summary=None))
        assert "## MD&A Summary" not in md

    def test_no_risk_factors_section_when_empty(self):
        md = to_markdown(_make_result(top_risk_factors=[]))
        assert "## Risk Factors" not in md


# ---------------------------------------------------------------------------
# to_comparative_table tests
# ---------------------------------------------------------------------------

class TestToComparativeTable:
    def test_table_includes_all_companies(self):
        results = [
            _make_result(company_name="Acme Corp", source="acme.pdf"),
            _make_result(company_name="Beta Inc", source="beta.pdf"),
            _make_result(company_name="Gamma Ltd", source="gamma.pdf"),
        ]
        table = to_comparative_table(results)
        assert "Acme Corp" in table
        assert "Beta Inc" in table
        assert "Gamma Ltd" in table

    def test_table_header_contains_required_columns(self):
        table = to_comparative_table([_make_result()])
        assert "Company" in table
        assert "Fiscal Year" in table
        assert "Revenue" in table
        assert "Net Income" in table

    def test_na_shown_for_unavailable_metrics(self):
        extraction = _make_extraction()
        extraction.revenue = _make_metric(value=None, available=False)
        result = _make_result()
        result.metrics = extraction
        table = to_comparative_table([result])
        assert "N/A" in table

    def test_na_shown_for_uncomputable_ratios(self):
        result = _make_result()
        result.roe = _make_ratio(value=None, computable=False)
        table = to_comparative_table([result])
        assert "N/A" in table

    def test_single_company_produces_one_data_row(self):
        table = to_comparative_table([_make_result()])
        # Header + separator + 1 data row = 3 lines (plus trailing newline)
        lines = [line for line in table.strip().splitlines() if line.startswith("|")]
        assert len(lines) == 3  # header, separator, one data row
