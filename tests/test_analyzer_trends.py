"""Unit tests for Analyzer trend analysis (task 6.4).

Tests cover:
- compute_yoy_changes: percentage change calculation, sorting, unavailable/zero metrics
- compute_trend_flags: streak detection for growth/decline, edge cases
"""

from __future__ import annotations

import pytest

from financial_analysis_tool.analyzer import compute_yoy_changes, compute_trend_flags
from financial_analysis_tool.models import ExtractionResult, MetricValue, YoYChange, TrendFlag


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mv(value: float | None, available: bool = True) -> MetricValue:
    return MetricValue(value=value, unit=None, available=available, unavailable_reason=None)


def _unavailable() -> MetricValue:
    return MetricValue(value=None, unit=None, available=False, unavailable_reason="not found")


def _make_extraction(fiscal_year: int | None, revenue: float | None = None, revenue_available: bool = True) -> ExtractionResult:
    """Build a minimal ExtractionResult with all metrics set to unavailable except revenue."""
    na = _unavailable()
    return ExtractionResult(
        source="test",
        company_name="TestCo",
        fiscal_year=fiscal_year,
        revenue=_mv(revenue, revenue_available) if revenue_available else _unavailable(),
        gross_profit=na,
        operating_income=na,
        net_income=na,
        total_assets=na,
        total_liabilities=na,
        shareholders_equity=na,
        operating_cash_flow=na,
        investing_cash_flow=na,
        financing_cash_flow=na,
        eps=na,
        dividends_per_share=na,
        mda_text=None,
        risk_factors_text=None,
    )


def _make_full_extraction(fiscal_year: int, revenue: float) -> ExtractionResult:
    """Build an ExtractionResult with all metrics set to the given revenue value."""
    mv = _mv(revenue)
    return ExtractionResult(
        source="test",
        company_name="TestCo",
        fiscal_year=fiscal_year,
        revenue=mv,
        gross_profit=mv,
        operating_income=mv,
        net_income=mv,
        total_assets=mv,
        total_liabilities=mv,
        shareholders_equity=mv,
        operating_cash_flow=mv,
        investing_cash_flow=mv,
        financing_cash_flow=mv,
        eps=mv,
        dividends_per_share=mv,
        mda_text=None,
        risk_factors_text=None,
    )


def _yoy(metric: str, from_year: int, to_year: int, pct: float | None) -> YoYChange:
    return YoYChange(metric_name=metric, from_year=from_year, to_year=to_year, percentage_change=pct)


# ---------------------------------------------------------------------------
# compute_yoy_changes tests
# ---------------------------------------------------------------------------

class TestComputeYoYChanges:

    def test_two_extractions_correct_percentage_change(self):
        """Two extractions with known revenue values produce correct percentage change."""
        e1 = _make_extraction(2021, revenue=1000.0)
        e2 = _make_extraction(2022, revenue=1200.0)
        changes = compute_yoy_changes([e1, e2])
        revenue_changes = [c for c in changes if c.metric_name == "revenue"]
        assert len(revenue_changes) == 1
        assert revenue_changes[0].from_year == 2021
        assert revenue_changes[0].to_year == 2022
        assert revenue_changes[0].percentage_change == pytest.approx(20.0)

    def test_three_extractions_two_yoy_entries_per_metric(self):
        """Three extractions produce two YoYChange entries per metric."""
        e1 = _make_extraction(2020, revenue=1000.0)
        e2 = _make_extraction(2021, revenue=1100.0)
        e3 = _make_extraction(2022, revenue=1210.0)
        changes = compute_yoy_changes([e1, e2, e3])
        revenue_changes = [c for c in changes if c.metric_name == "revenue"]
        assert len(revenue_changes) == 2
        assert revenue_changes[0].from_year == 2020
        assert revenue_changes[0].to_year == 2021
        assert revenue_changes[1].from_year == 2021
        assert revenue_changes[1].to_year == 2022

    def test_extractions_sorted_by_fiscal_year_regardless_of_input_order(self):
        """Extractions are sorted by fiscal_year before computing changes."""
        e2022 = _make_extraction(2022, revenue=1200.0)
        e2020 = _make_extraction(2020, revenue=1000.0)
        e2021 = _make_extraction(2021, revenue=1100.0)
        changes = compute_yoy_changes([e2022, e2020, e2021])
        revenue_changes = [c for c in changes if c.metric_name == "revenue"]
        assert len(revenue_changes) == 2
        assert revenue_changes[0].from_year == 2020
        assert revenue_changes[0].to_year == 2021
        assert revenue_changes[1].from_year == 2021
        assert revenue_changes[1].to_year == 2022

    def test_unavailable_metric_percentage_change_is_none(self):
        """Unavailable metric results in percentage_change=None."""
        e1 = _make_extraction(2021, revenue_available=False)
        e2 = _make_extraction(2022, revenue=1200.0)
        changes = compute_yoy_changes([e1, e2])
        revenue_changes = [c for c in changes if c.metric_name == "revenue"]
        assert len(revenue_changes) == 1
        assert revenue_changes[0].percentage_change is None

    def test_zero_from_value_percentage_change_is_none(self):
        """Zero from_value results in percentage_change=None (division by zero guard)."""
        e1 = _make_extraction(2021, revenue=0.0)
        e2 = _make_extraction(2022, revenue=1000.0)
        changes = compute_yoy_changes([e1, e2])
        revenue_changes = [c for c in changes if c.metric_name == "revenue"]
        assert len(revenue_changes) == 1
        assert revenue_changes[0].percentage_change is None

    def test_single_extraction_returns_empty_list(self):
        """Single extraction produces no YoYChange entries (no pairs)."""
        e1 = _make_extraction(2022, revenue=1000.0)
        changes = compute_yoy_changes([e1])
        assert changes == []

    def test_extractions_with_fiscal_year_none_are_skipped(self):
        """Extractions with fiscal_year=None are excluded from computation."""
        e_none = _make_extraction(None, revenue=500.0)
        e1 = _make_extraction(2021, revenue=1000.0)
        e2 = _make_extraction(2022, revenue=1200.0)
        changes = compute_yoy_changes([e_none, e1, e2])
        revenue_changes = [c for c in changes if c.metric_name == "revenue"]
        # Only one pair: 2021→2022
        assert len(revenue_changes) == 1
        assert revenue_changes[0].from_year == 2021
        assert revenue_changes[0].to_year == 2022


# ---------------------------------------------------------------------------
# compute_trend_flags tests
# ---------------------------------------------------------------------------

class TestComputeTrendFlags:

    def test_exactly_3_consecutive_growth_emits_flag(self):
        """Exactly 3 consecutive growth changes emit a TrendFlag with consecutive_years=3."""
        changes = [
            _yoy("revenue", 2020, 2021, 10.0),
            _yoy("revenue", 2021, 2022, 5.0),
            _yoy("revenue", 2022, 2023, 8.0),
        ]
        flags = compute_trend_flags(changes)
        assert len(flags) == 1
        assert flags[0].metric_name == "revenue"
        assert flags[0].direction == "growth"
        assert flags[0].consecutive_years == 3

    def test_exactly_3_consecutive_decline_emits_flag(self):
        """Exactly 3 consecutive decline changes emit a TrendFlag with consecutive_years=3."""
        changes = [
            _yoy("revenue", 2020, 2021, -10.0),
            _yoy("revenue", 2021, 2022, -5.0),
            _yoy("revenue", 2022, 2023, -8.0),
        ]
        flags = compute_trend_flags(changes)
        assert len(flags) == 1
        assert flags[0].metric_name == "revenue"
        assert flags[0].direction == "decline"
        assert flags[0].consecutive_years == 3

    def test_only_2_consecutive_growth_no_flag(self):
        """Only 2 consecutive growth changes produce no flag."""
        changes = [
            _yoy("revenue", 2021, 2022, 10.0),
            _yoy("revenue", 2022, 2023, 5.0),
        ]
        flags = compute_trend_flags(changes)
        assert flags == []

    def test_only_1_change_no_flag(self):
        """A single YoYChange produces no flag."""
        changes = [_yoy("revenue", 2022, 2023, 15.0)]
        flags = compute_trend_flags(changes)
        assert flags == []

    def test_4_consecutive_growth_emits_flag_with_consecutive_years_4(self):
        """4 consecutive growth changes emit a TrendFlag with consecutive_years=4."""
        changes = [
            _yoy("revenue", 2019, 2020, 5.0),
            _yoy("revenue", 2020, 2021, 10.0),
            _yoy("revenue", 2021, 2022, 7.0),
            _yoy("revenue", 2022, 2023, 3.0),
        ]
        flags = compute_trend_flags(changes)
        assert len(flags) == 1
        assert flags[0].consecutive_years == 4
        assert flags[0].direction == "growth"

    def test_none_value_breaks_streak_no_flag_if_streak_less_than_3(self):
        """None percentage_change breaks the streak; no flag if streak was < 3."""
        changes = [
            _yoy("revenue", 2020, 2021, 10.0),
            _yoy("revenue", 2021, 2022, 5.0),
            _yoy("revenue", 2022, 2023, None),
            _yoy("revenue", 2023, 2024, 8.0),
        ]
        flags = compute_trend_flags(changes)
        assert flags == []

    def test_zero_value_breaks_streak_no_flag_if_streak_less_than_3(self):
        """Zero percentage_change breaks the streak; no flag if streak was < 3."""
        changes = [
            _yoy("revenue", 2020, 2021, 10.0),
            _yoy("revenue", 2021, 2022, 5.0),
            _yoy("revenue", 2022, 2023, 0.0),
            _yoy("revenue", 2023, 2024, 8.0),
        ]
        flags = compute_trend_flags(changes)
        assert flags == []

    def test_mixed_directions_no_flag(self):
        """Growth followed by decline produces no flag."""
        changes = [
            _yoy("revenue", 2020, 2021, 10.0),
            _yoy("revenue", 2021, 2022, 5.0),
            _yoy("revenue", 2022, 2023, -3.0),
        ]
        flags = compute_trend_flags(changes)
        assert flags == []
