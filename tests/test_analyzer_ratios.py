"""Unit tests for Analyzer ratio computation (task 5.1).

Tests cover:
- Computable ratios: ROE, ROA, net_profit_margin, debt_to_equity
- Uncomputable ratios: current_ratio, quick_ratio, interest_coverage
- Handling of unavailable / zero-denominator inputs
"""

from __future__ import annotations

import pytest

from financial_analysis_tool.analyzer import analyze, _ratio, _compute_ratios
from financial_analysis_tool.models import ExtractionResult, MetricValue, RatioValue


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mv(value: float | None, available: bool = True, reason: str | None = None) -> MetricValue:
    return MetricValue(value=value, unit=None, available=available, unavailable_reason=reason)


def _make_extraction(
    net_income: float | None = 100.0,
    revenue: float | None = 1000.0,
    total_assets: float | None = 500.0,
    total_liabilities: float | None = 200.0,
    shareholders_equity: float | None = 300.0,
    net_income_available: bool = True,
    revenue_available: bool = True,
    total_assets_available: bool = True,
    total_liabilities_available: bool = True,
    shareholders_equity_available: bool = True,
) -> ExtractionResult:
    return ExtractionResult(
        source="test",
        company_name="TestCo",
        fiscal_year=2023,
        revenue=_mv(revenue, revenue_available),
        gross_profit=_mv(800.0),
        operating_income=_mv(150.0),
        net_income=_mv(net_income, net_income_available),
        total_assets=_mv(total_assets, total_assets_available),
        total_liabilities=_mv(total_liabilities, total_liabilities_available),
        shareholders_equity=_mv(shareholders_equity, shareholders_equity_available),
        operating_cash_flow=_mv(120.0),
        investing_cash_flow=_mv(-50.0),
        financing_cash_flow=_mv(-30.0),
        eps=_mv(2.5),
        dividends_per_share=_mv(1.0),
        mda_text=None,
        risk_factors_text=None,
    )


# ---------------------------------------------------------------------------
# _ratio helper tests
# ---------------------------------------------------------------------------

class TestRatioHelper:
    def test_computable_ratio(self):
        result = _ratio(_mv(100.0), _mv(200.0))
        assert result.computable is True
        assert result.value == pytest.approx(0.5)
        assert result.uncomputable_reason is None

    def test_explicit_uncomputable_reason(self):
        result = _ratio(_mv(100.0), _mv(200.0), uncomputable_reason="data not available")
        assert result.computable is False
        assert result.value is None
        assert result.uncomputable_reason == "data not available"

    def test_numerator_unavailable(self):
        result = _ratio(_mv(None, available=False, reason="missing"), _mv(200.0))
        assert result.computable is False
        assert result.value is None
        assert "numerator" in result.uncomputable_reason

    def test_denominator_unavailable(self):
        result = _ratio(_mv(100.0), _mv(None, available=False, reason="missing"))
        assert result.computable is False
        assert result.value is None
        assert "denominator" in result.uncomputable_reason

    def test_denominator_zero(self):
        result = _ratio(_mv(100.0), _mv(0.0))
        assert result.computable is False
        assert result.value is None
        assert "zero" in result.uncomputable_reason

    def test_numerator_value_none_but_available_flag_true(self):
        # available=True but value=None should still be uncomputable
        result = _ratio(_mv(None, available=True), _mv(200.0))
        assert result.computable is False


# ---------------------------------------------------------------------------
# Profitability ratios
# ---------------------------------------------------------------------------

class TestProfitabilityRatios:
    def test_roe_computed_correctly(self):
        extraction = _make_extraction(net_income=100.0, shareholders_equity=400.0)
        ratios = _compute_ratios(extraction)
        assert ratios["roe"].computable is True
        assert ratios["roe"].value == pytest.approx(0.25)

    def test_roa_computed_correctly(self):
        extraction = _make_extraction(net_income=50.0, total_assets=500.0)
        ratios = _compute_ratios(extraction)
        assert ratios["roa"].computable is True
        assert ratios["roa"].value == pytest.approx(0.1)

    def test_net_profit_margin_computed_correctly(self):
        extraction = _make_extraction(net_income=200.0, revenue=1000.0)
        ratios = _compute_ratios(extraction)
        assert ratios["net_profit_margin"].computable is True
        assert ratios["net_profit_margin"].value == pytest.approx(0.2)

    def test_roe_uncomputable_when_equity_unavailable(self):
        extraction = _make_extraction(shareholders_equity_available=False, shareholders_equity=None)
        ratios = _compute_ratios(extraction)
        assert ratios["roe"].computable is False
        assert ratios["roe"].value is None

    def test_roa_uncomputable_when_assets_unavailable(self):
        extraction = _make_extraction(total_assets_available=False, total_assets=None)
        ratios = _compute_ratios(extraction)
        assert ratios["roa"].computable is False

    def test_net_profit_margin_uncomputable_when_revenue_unavailable(self):
        extraction = _make_extraction(revenue_available=False, revenue=None)
        ratios = _compute_ratios(extraction)
        assert ratios["net_profit_margin"].computable is False

    def test_roe_uncomputable_when_equity_zero(self):
        extraction = _make_extraction(shareholders_equity=0.0)
        ratios = _compute_ratios(extraction)
        assert ratios["roe"].computable is False
        assert "zero" in ratios["roe"].uncomputable_reason

    def test_net_profit_margin_uncomputable_when_revenue_zero(self):
        extraction = _make_extraction(revenue=0.0)
        ratios = _compute_ratios(extraction)
        assert ratios["net_profit_margin"].computable is False


# ---------------------------------------------------------------------------
# Leverage ratios
# ---------------------------------------------------------------------------

class TestLeverageRatios:
    def test_debt_to_equity_computed_correctly(self):
        extraction = _make_extraction(total_liabilities=300.0, shareholders_equity=150.0)
        ratios = _compute_ratios(extraction)
        assert ratios["debt_to_equity"].computable is True
        assert ratios["debt_to_equity"].value == pytest.approx(2.0)

    def test_debt_to_equity_uncomputable_when_equity_unavailable(self):
        extraction = _make_extraction(shareholders_equity_available=False, shareholders_equity=None)
        ratios = _compute_ratios(extraction)
        assert ratios["debt_to_equity"].computable is False

    def test_interest_coverage_always_uncomputable(self):
        extraction = _make_extraction()
        ratios = _compute_ratios(extraction)
        assert ratios["interest_coverage"].computable is False
        assert ratios["interest_coverage"].value is None
        assert ratios["interest_coverage"].uncomputable_reason is not None
        assert "interest" in ratios["interest_coverage"].uncomputable_reason.lower()


# ---------------------------------------------------------------------------
# Liquidity ratios
# ---------------------------------------------------------------------------

class TestLiquidityRatios:
    def test_current_ratio_always_uncomputable(self):
        extraction = _make_extraction()
        ratios = _compute_ratios(extraction)
        assert ratios["current_ratio"].computable is False
        assert ratios["current_ratio"].value is None
        assert ratios["current_ratio"].uncomputable_reason is not None

    def test_quick_ratio_always_uncomputable(self):
        extraction = _make_extraction()
        ratios = _compute_ratios(extraction)
        assert ratios["quick_ratio"].computable is False
        assert ratios["quick_ratio"].value is None
        assert ratios["quick_ratio"].uncomputable_reason is not None


# ---------------------------------------------------------------------------
# analyze() integration
# ---------------------------------------------------------------------------

class TestAnalyzeFunction:
    def test_analyze_returns_analysis_result(self):
        extraction = _make_extraction()
        result = analyze(extraction)
        assert result.company_name == "TestCo"
        assert result.fiscal_year == 2023
        assert result.source == "test"
        assert result.metrics is extraction

    def test_analyze_populates_all_ratios(self):
        extraction = _make_extraction()
        result = analyze(extraction)
        assert isinstance(result.roe, RatioValue)
        assert isinstance(result.roa, RatioValue)
        assert isinstance(result.net_profit_margin, RatioValue)
        assert isinstance(result.debt_to_equity, RatioValue)
        assert isinstance(result.current_ratio, RatioValue)
        assert isinstance(result.quick_ratio, RatioValue)
        assert isinstance(result.interest_coverage, RatioValue)

    def test_analyze_stubs_are_empty(self):
        extraction = _make_extraction()
        result = analyze(extraction)
        assert result.yoy_changes == []
        assert result.trend_flags == []
        assert result.mda_summary is None
        assert result.top_risk_factors == []
        assert result.errors == []

    def test_analyze_computable_ratios_with_known_values(self):
        extraction = _make_extraction(
            net_income=100.0,
            revenue=500.0,
            total_assets=1000.0,
            shareholders_equity=400.0,
            total_liabilities=600.0,
        )
        result = analyze(extraction)
        assert result.roe.computable is True
        assert result.roe.value == pytest.approx(0.25)   # 100/400
        assert result.roa.computable is True
        assert result.roa.value == pytest.approx(0.1)    # 100/1000
        assert result.net_profit_margin.computable is True
        assert result.net_profit_margin.value == pytest.approx(0.2)  # 100/500
        assert result.debt_to_equity.computable is True
        assert result.debt_to_equity.value == pytest.approx(1.5)     # 600/400

    def test_analyze_all_metrics_unavailable(self):
        extraction = _make_extraction(
            net_income_available=False, net_income=None,
            revenue_available=False, revenue=None,
            total_assets_available=False, total_assets=None,
            total_liabilities_available=False, total_liabilities=None,
            shareholders_equity_available=False, shareholders_equity=None,
        )
        result = analyze(extraction)
        assert result.roe.computable is False
        assert result.roa.computable is False
        assert result.net_profit_margin.computable is False
        assert result.debt_to_equity.computable is False
