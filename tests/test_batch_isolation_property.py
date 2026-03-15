"""Property-based tests for batch isolation.

**Validates: Requirements 8.3**

Property 5: A failure in one document's pipeline does not affect the results
of other documents in the same batch.
"""

from __future__ import annotations

from unittest.mock import patch

from hypothesis import given, settings
from hypothesis import strategies as st

from financial_analysis_tool.analyzer import analyze_batch
from financial_analysis_tool.models import ExtractionResult, MetricValue


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

def _unavailable() -> MetricValue:
    return MetricValue(value=None, unit=None, available=False, unavailable_reason="not found")


st_source = st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd")))

st_extraction = st.builds(
    ExtractionResult,
    source=st_source,
    company_name=st.none(),
    fiscal_year=st.none(),
    revenue=st.just(_unavailable()),
    gross_profit=st.just(_unavailable()),
    operating_income=st.just(_unavailable()),
    net_income=st.just(_unavailable()),
    total_assets=st.just(_unavailable()),
    total_liabilities=st.just(_unavailable()),
    shareholders_equity=st.just(_unavailable()),
    operating_cash_flow=st.just(_unavailable()),
    investing_cash_flow=st.just(_unavailable()),
    financing_cash_flow=st.just(_unavailable()),
    eps=st.just(_unavailable()),
    dividends_per_share=st.just(_unavailable()),
    mda_text=st.none(),
    risk_factors_text=st.none(),
)


# ---------------------------------------------------------------------------
# Property tests
# ---------------------------------------------------------------------------

@given(extractions=st.lists(st_extraction, min_size=1, max_size=10))
@settings(max_examples=100)
def test_successful_plus_failed_equals_total(extractions: list[ExtractionResult]) -> None:
    """Property 5a: len(successful) + len(failed) == len(input) for any batch.

    **Validates: Requirements 8.3**
    """
    result = analyze_batch(extractions)
    assert len(result.successful) + len(result.failed) == len(extractions)


@given(extractions=st.lists(st_extraction, min_size=1, max_size=10))
@settings(max_examples=100)
def test_all_valid_inputs_produce_no_failures(extractions: list[ExtractionResult]) -> None:
    """Property 5b: When all inputs are valid, there are no failed documents.

    **Validates: Requirements 8.3**
    """
    result = analyze_batch(extractions)
    assert len(result.failed) == 0
    assert len(result.successful) == len(extractions)


@given(
    valid_extractions=st.lists(st_extraction, min_size=1, max_size=8),
    failing_extractions=st.lists(st_extraction, min_size=1, max_size=4),
)
@settings(max_examples=100)
def test_failures_do_not_affect_successful_results(
    valid_extractions: list[ExtractionResult],
    failing_extractions: list[ExtractionResult],
) -> None:
    """Property 5c: A failure in one document does not affect the results of others.

    We patch analyze() to raise for specific sources (the failing ones), then verify
    that the successful results correspond exactly to the valid extractions.

    **Validates: Requirements 8.3**
    """
    # Ensure sources are unique across both lists to avoid ambiguity
    for i, e in enumerate(valid_extractions):
        object.__setattr__(e, "source", f"valid_{i}")
    for i, e in enumerate(failing_extractions):
        object.__setattr__(e, "source", f"failing_{i}")

    failing_sources = {e.source for e in failing_extractions}
    valid_sources = {e.source for e in valid_extractions}
    all_extractions = valid_extractions + failing_extractions

    import financial_analysis_tool.analyzer as analyzer_module
    original_analyze = analyzer_module.analyze

    def patched_analyze(extraction: ExtractionResult, extractions=None):
        if extraction.source in failing_sources:
            raise RuntimeError(f"Simulated failure for {extraction.source}")
        return original_analyze(extraction, extractions)

    with patch.object(analyzer_module, "analyze", side_effect=patched_analyze):
        result = analyze_batch(all_extractions)

    # Successful results must come from valid sources only
    successful_sources = {r.source for r in result.successful}
    assert successful_sources == valid_sources, (
        f"Expected successful sources {valid_sources}, got {successful_sources}"
    )

    # Failed results must come from failing sources only
    failed_sources = {f.source for f in result.failed}
    assert failed_sources == failing_sources, (
        f"Expected failed sources {failing_sources}, got {failed_sources}"
    )

    # Total count invariant
    assert len(result.successful) + len(result.failed) == len(all_extractions)


@given(
    valid_extractions=st.lists(st_extraction, min_size=2, max_size=8),
    fail_index=st.integers(min_value=0, max_value=7),
)
@settings(max_examples=100)
def test_single_failure_leaves_others_unaffected(
    valid_extractions: list[ExtractionResult],
    fail_index: int,
) -> None:
    """Property 5d: A single failure in a batch leaves all other documents unaffected.

    **Validates: Requirements 8.3**
    """
    # Assign unique sources
    for i, e in enumerate(valid_extractions):
        object.__setattr__(e, "source", f"doc_{i}")

    # Pick one to fail (clamp to valid range)
    idx = fail_index % len(valid_extractions)
    failing_source = valid_extractions[idx].source
    expected_successful_sources = {e.source for e in valid_extractions if e.source != failing_source}

    import financial_analysis_tool.analyzer as analyzer_module
    original_analyze = analyzer_module.analyze

    def patched_analyze(extraction: ExtractionResult, extractions=None):
        if extraction.source == failing_source:
            raise ValueError(f"Simulated failure for {extraction.source}")
        return original_analyze(extraction, extractions)

    with patch.object(analyzer_module, "analyze", side_effect=patched_analyze):
        result = analyze_batch(valid_extractions)

    assert len(result.failed) == 1
    assert result.failed[0].source == failing_source
    assert len(result.successful) == len(valid_extractions) - 1

    successful_sources = {r.source for r in result.successful}
    assert successful_sources == expected_successful_sources
