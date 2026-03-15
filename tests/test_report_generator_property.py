"""Property-based tests for Markdown report generation.

**Validates: Requirements 6.4, 7.3**

Property 4: to_markdown(result) is deterministic — calling it twice on the
same AnalysisResult always produces identical output (round-trip stability).
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from financial_analysis_tool.models import (
    AnalysisResult,
    ExtractionResult,
    MetricValue,
    RatioValue,
)
from financial_analysis_tool.report_generator import to_markdown


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

st_finite_float = st.floats(
    allow_nan=False,
    allow_infinity=False,
    min_value=-1e15,
    max_value=1e15,
)

st_metric_value = st.one_of(
    # available metric
    st.builds(
        MetricValue,
        value=st_finite_float,
        unit=st.one_of(st.none(), st.just("USD millions"), st.just("USD")),
        available=st.just(True),
        unavailable_reason=st.none(),
    ),
    # unavailable metric
    st.builds(
        MetricValue,
        value=st.none(),
        unit=st.none(),
        available=st.just(False),
        unavailable_reason=st.just("not found"),
    ),
)

st_ratio_value = st.one_of(
    # computable ratio
    st.builds(
        RatioValue,
        value=st_finite_float,
        computable=st.just(True),
        uncomputable_reason=st.none(),
    ),
    # uncomputable ratio
    st.builds(
        RatioValue,
        value=st.none(),
        computable=st.just(False),
        uncomputable_reason=st.just("missing data"),
    ),
)

st_extraction_result = st.builds(
    ExtractionResult,
    source=st.just("test"),
    company_name=st.one_of(st.none(), st.text(max_size=50)),
    fiscal_year=st.one_of(st.none(), st.integers(min_value=1900, max_value=2100)),
    revenue=st_metric_value,
    gross_profit=st_metric_value,
    operating_income=st_metric_value,
    net_income=st_metric_value,
    total_assets=st_metric_value,
    total_liabilities=st_metric_value,
    shareholders_equity=st_metric_value,
    operating_cash_flow=st_metric_value,
    investing_cash_flow=st_metric_value,
    financing_cash_flow=st_metric_value,
    eps=st_metric_value,
    dividends_per_share=st_metric_value,
    mda_text=st.none(),
    risk_factors_text=st.none(),
)

# ≤500 words: generate text with at most 500 space-separated tokens
st_mda_summary = st.one_of(
    st.none(),
    st.lists(st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=20), min_size=0, max_size=500)
    .map(lambda words: " ".join(words)),
)

st_risk_factors = st.lists(
    st.text(max_size=100),
    min_size=0,
    max_size=5,
)

st_analysis_result = st.builds(
    AnalysisResult,
    company_name=st.one_of(st.none(), st.text(max_size=100)),
    fiscal_year=st.one_of(st.none(), st.integers(min_value=1900, max_value=2100)),
    source=st.just("test"),
    metrics=st_extraction_result,
    current_ratio=st_ratio_value,
    quick_ratio=st_ratio_value,
    roe=st_ratio_value,
    roa=st_ratio_value,
    net_profit_margin=st_ratio_value,
    debt_to_equity=st_ratio_value,
    interest_coverage=st_ratio_value,
    yoy_changes=st.just([]),
    trend_flags=st.just([]),
    mda_summary=st_mda_summary,
    top_risk_factors=st_risk_factors,
    errors=st.just([]),
)


# ---------------------------------------------------------------------------
# Property tests
# ---------------------------------------------------------------------------

@given(result=st_analysis_result)
@settings(max_examples=200)
def test_to_markdown_is_deterministic(result: AnalysisResult) -> None:
    """Property 4a: to_markdown(result) == to_markdown(result) for any AnalysisResult.

    Calling to_markdown on the same object twice must produce identical output.

    **Validates: Requirements 6.4, 7.3**
    """
    first = to_markdown(result)
    second = to_markdown(result)
    assert first == second, "to_markdown must be deterministic"


@given(result=st_analysis_result)
@settings(max_examples=200)
def test_to_markdown_contains_required_section_headers(result: AnalysisResult) -> None:
    """Property 4b: The Markdown output always contains the required section headers.

    **Validates: Requirements 6.4, 7.3**
    """
    md = to_markdown(result)
    assert "## Financial Metrics" in md, "Missing '## Financial Metrics' section"
    assert "## Financial Ratios" in md, "Missing '## Financial Ratios' section"


@given(result=st_analysis_result)
@settings(max_examples=200)
def test_to_markdown_starts_with_report_header(result: AnalysisResult) -> None:
    """Property 4c: The Markdown output always starts with the report title header.

    **Validates: Requirements 6.4, 7.3**
    """
    md = to_markdown(result)
    assert md.startswith("# Financial Analysis Report"), (
        f"Expected report to start with '# Financial Analysis Report', got: {md[:80]!r}"
    )


@given(result=st_analysis_result)
@settings(max_examples=200)
def test_to_markdown_ends_with_newline(result: AnalysisResult) -> None:
    """Property 4d: The Markdown output always ends with a newline character.

    **Validates: Requirements 6.4, 7.3**
    """
    md = to_markdown(result)
    assert md.endswith("\n"), (
        f"Expected report to end with '\\n', got last chars: {md[-10:]!r}"
    )
