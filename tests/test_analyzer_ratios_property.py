"""Property-based tests for ratio computation.

**Validates: Requirements 3.4**

Property 2: If all required inputs are available, ratio is computable;
if any required input is unavailable, ratio is marked uncomputable.
"""

from __future__ import annotations

import math

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from financial_analysis_tool.analyzer import _compute_ratios
from financial_analysis_tool.models import ExtractionResult, MetricValue


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

def _unavailable_metric() -> MetricValue:
    return MetricValue(value=None, unit=None, available=False, unavailable_reason="not found")


st_finite_float = st.floats(
    allow_nan=False,
    allow_infinity=False,
    min_value=-1e15,
    max_value=1e15,
)

st_nonzero_float = st_finite_float.filter(lambda x: x != 0.0)

st_available_metric = st.builds(
    MetricValue,
    value=st_finite_float,
    unit=st.none(),
    available=st.just(True),
    unavailable_reason=st.none(),
)

st_unavailable_metric = st.one_of(
    # available=False
    st.builds(
        MetricValue,
        value=st.none(),
        unit=st.none(),
        available=st.just(False),
        unavailable_reason=st.just("not found"),
    ),
    # available=True but value is None
    st.builds(
        MetricValue,
        value=st.none(),
        unit=st.none(),
        available=st.just(True),
        unavailable_reason=st.just("value missing"),
    ),
)


def _make_extraction(
    net_income: MetricValue,
    shareholders_equity: MetricValue,
    total_assets: MetricValue,
    revenue: MetricValue,
    total_liabilities: MetricValue,
) -> ExtractionResult:
    """Build a minimal ExtractionResult with the given key metrics."""
    unavail = _unavailable_metric()
    return ExtractionResult(
        source="test",
        company_name=None,
        fiscal_year=None,
        revenue=revenue,
        gross_profit=unavail,
        operating_income=unavail,
        net_income=net_income,
        total_assets=total_assets,
        total_liabilities=total_liabilities,
        shareholders_equity=shareholders_equity,
        operating_cash_flow=unavail,
        investing_cash_flow=unavail,
        financing_cash_flow=unavail,
        eps=unavail,
        dividends_per_share=unavail,
        mda_text=None,
        risk_factors_text=None,
    )


# ---------------------------------------------------------------------------
# Property tests
# ---------------------------------------------------------------------------

@given(
    net_income=st_available_metric,
    shareholders_equity=st.builds(
        MetricValue,
        value=st_nonzero_float,
        unit=st.none(),
        available=st.just(True),
        unavailable_reason=st.none(),
    ),
    total_assets=st.builds(
        MetricValue,
        value=st_nonzero_float,
        unit=st.none(),
        available=st.just(True),
        unavailable_reason=st.none(),
    ),
    revenue=st.builds(
        MetricValue,
        value=st_nonzero_float,
        unit=st.none(),
        available=st.just(True),
        unavailable_reason=st.none(),
    ),
    total_liabilities=st_available_metric,
)
@settings(max_examples=200)
def test_all_inputs_available_ratios_are_computable(
    net_income: MetricValue,
    shareholders_equity: MetricValue,
    total_assets: MetricValue,
    revenue: MetricValue,
    total_liabilities: MetricValue,
) -> None:
    """Property 2a: When all required inputs are available and denominators are non-zero,
    ROE, ROA, net_profit_margin, and debt_to_equity must be computable.

    **Validates: Requirements 3.4**
    """
    extraction = _make_extraction(
        net_income=net_income,
        shareholders_equity=shareholders_equity,
        total_assets=total_assets,
        revenue=revenue,
        total_liabilities=total_liabilities,
    )
    ratios = _compute_ratios(extraction)

    assert ratios["roe"].computable is True, f"roe should be computable, got: {ratios['roe']}"
    assert ratios["roe"].value is not None

    assert ratios["roa"].computable is True, f"roa should be computable, got: {ratios['roa']}"
    assert ratios["roa"].value is not None

    assert ratios["net_profit_margin"].computable is True, (
        f"net_profit_margin should be computable, got: {ratios['net_profit_margin']}"
    )
    assert ratios["net_profit_margin"].value is not None

    assert ratios["debt_to_equity"].computable is True, (
        f"debt_to_equity should be computable, got: {ratios['debt_to_equity']}"
    )
    assert ratios["debt_to_equity"].value is not None


@given(
    net_income=st_unavailable_metric,
    shareholders_equity=st_available_metric,
    total_assets=st_available_metric,
    revenue=st_available_metric,
    total_liabilities=st_available_metric,
)
@settings(max_examples=100)
def test_unavailable_numerator_makes_ratio_uncomputable(
    net_income: MetricValue,
    shareholders_equity: MetricValue,
    total_assets: MetricValue,
    revenue: MetricValue,
    total_liabilities: MetricValue,
) -> None:
    """Property 2b: When net_income (numerator) is unavailable,
    ROE, ROA, and net_profit_margin must be uncomputable.

    **Validates: Requirements 3.4**
    """
    extraction = _make_extraction(
        net_income=net_income,
        shareholders_equity=shareholders_equity,
        total_assets=total_assets,
        revenue=revenue,
        total_liabilities=total_liabilities,
    )
    ratios = _compute_ratios(extraction)

    assert ratios["roe"].computable is False, f"roe should be uncomputable, got: {ratios['roe']}"
    assert ratios["roe"].value is None

    assert ratios["roa"].computable is False, f"roa should be uncomputable, got: {ratios['roa']}"
    assert ratios["roa"].value is None

    assert ratios["net_profit_margin"].computable is False, (
        f"net_profit_margin should be uncomputable, got: {ratios['net_profit_margin']}"
    )
    assert ratios["net_profit_margin"].value is None


@given(
    net_income=st_available_metric,
    shareholders_equity=st_unavailable_metric,
    total_assets=st_available_metric,
    revenue=st_available_metric,
    total_liabilities=st_available_metric,
)
@settings(max_examples=100)
def test_unavailable_denominator_makes_ratio_uncomputable(
    net_income: MetricValue,
    shareholders_equity: MetricValue,
    total_assets: MetricValue,
    revenue: MetricValue,
    total_liabilities: MetricValue,
) -> None:
    """Property 2c: When shareholders_equity (denominator) is unavailable,
    ROE and debt_to_equity must be uncomputable.

    **Validates: Requirements 3.4**
    """
    extraction = _make_extraction(
        net_income=net_income,
        shareholders_equity=shareholders_equity,
        total_assets=total_assets,
        revenue=revenue,
        total_liabilities=total_liabilities,
    )
    ratios = _compute_ratios(extraction)

    assert ratios["roe"].computable is False, f"roe should be uncomputable, got: {ratios['roe']}"
    assert ratios["roe"].value is None

    assert ratios["debt_to_equity"].computable is False, (
        f"debt_to_equity should be uncomputable, got: {ratios['debt_to_equity']}"
    )
    assert ratios["debt_to_equity"].value is None


@given(
    net_income=st_available_metric,
    shareholders_equity=st.builds(
        MetricValue,
        value=st.just(0.0),
        unit=st.none(),
        available=st.just(True),
        unavailable_reason=st.none(),
    ),
    total_assets=st.builds(
        MetricValue,
        value=st.just(0.0),
        unit=st.none(),
        available=st.just(True),
        unavailable_reason=st.none(),
    ),
    revenue=st.builds(
        MetricValue,
        value=st.just(0.0),
        unit=st.none(),
        available=st.just(True),
        unavailable_reason=st.none(),
    ),
    total_liabilities=st_available_metric,
)
@settings(max_examples=50)
def test_zero_denominator_makes_ratio_uncomputable(
    net_income: MetricValue,
    shareholders_equity: MetricValue,
    total_assets: MetricValue,
    revenue: MetricValue,
    total_liabilities: MetricValue,
) -> None:
    """Property 2d: When a denominator is zero, the ratio must be uncomputable.

    **Validates: Requirements 3.4**
    """
    extraction = _make_extraction(
        net_income=net_income,
        shareholders_equity=shareholders_equity,
        total_assets=total_assets,
        revenue=revenue,
        total_liabilities=total_liabilities,
    )
    ratios = _compute_ratios(extraction)

    assert ratios["roe"].computable is False, f"roe should be uncomputable with zero equity, got: {ratios['roe']}"
    assert ratios["roe"].value is None

    assert ratios["roa"].computable is False, f"roa should be uncomputable with zero assets, got: {ratios['roa']}"
    assert ratios["roa"].value is None

    assert ratios["net_profit_margin"].computable is False, (
        f"net_profit_margin should be uncomputable with zero revenue, got: {ratios['net_profit_margin']}"
    )
    assert ratios["net_profit_margin"].value is None
