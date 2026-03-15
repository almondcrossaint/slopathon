"""Unit tests for batch processing.

Covers analyze_batch(), to_comparative_table(), and pipeline.run().

Requirements: 8.1, 8.2, 8.3, 8.4
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from financial_analysis_tool.analyzer import analyze_batch
from financial_analysis_tool.models import (
    AnalysisResult,
    BatchResult,
    ExtractionResult,
    FailedDocument,
    MetricValue,
    RatioValue,
)
from financial_analysis_tool.pipeline import run
from financial_analysis_tool.report_generator import to_comparative_table


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _unavailable() -> MetricValue:
    return MetricValue(value=None, unit=None, available=False, unavailable_reason="not found")


def _available(value: float) -> MetricValue:
    return MetricValue(value=value, unit="USD millions", available=True, unavailable_reason=None)


def make_extraction(source: str = "doc.pdf", company_name: str | None = "Acme Corp") -> ExtractionResult:
    """Build a minimal valid ExtractionResult."""
    return ExtractionResult(
        source=source,
        company_name=company_name,
        fiscal_year=2023,
        revenue=_available(1000.0),
        gross_profit=_available(400.0),
        operating_income=_available(200.0),
        net_income=_available(150.0),
        total_assets=_available(5000.0),
        total_liabilities=_available(2000.0),
        shareholders_equity=_available(3000.0),
        operating_cash_flow=_available(300.0),
        investing_cash_flow=_unavailable(),
        financing_cash_flow=_unavailable(),
        eps=_unavailable(),
        dividends_per_share=_unavailable(),
        mda_text=None,
        risk_factors_text=None,
    )


def make_analysis_result(company_name: str = "Acme Corp", source: str = "doc.pdf") -> AnalysisResult:
    """Build a minimal AnalysisResult for use in report_generator tests."""
    extraction = make_extraction(source=source, company_name=company_name)
    _na = RatioValue(value=None, computable=False, uncomputable_reason="n/a")
    return AnalysisResult(
        company_name=company_name,
        fiscal_year=2023,
        source=source,
        metrics=extraction,
        current_ratio=_na,
        quick_ratio=_na,
        roe=_na,
        roa=_na,
        net_profit_margin=_na,
        debt_to_equity=_na,
        interest_coverage=_na,
        yoy_changes=[],
        trend_flags=[],
        mda_summary=None,
        top_risk_factors=[],
        errors=[],
    )


# ---------------------------------------------------------------------------
# analyze_batch() tests
# ---------------------------------------------------------------------------

class TestAnalyzeBatch:
    def test_all_valid_extractions_produce_all_successful(self):
        """All valid extractions → all successful, no failures."""
        extractions = [
            make_extraction("a.pdf", "Alpha"),
            make_extraction("b.pdf", "Beta"),
        ]
        result = analyze_batch(extractions)

        assert len(result.successful) == 2
        assert len(result.failed) == 0

    def test_one_failing_extraction_goes_to_failed_others_succeed(self):
        """One extraction raises → that one is in failed, others are in successful."""
        good = make_extraction("good.pdf", "GoodCo")
        bad = make_extraction("bad.pdf", "BadCo")

        import financial_analysis_tool.analyzer as analyzer_module
        original_analyze = analyzer_module.analyze

        def patched_analyze(extraction, extractions=None):
            if extraction.source == "bad.pdf":
                raise ValueError("simulated failure")
            return original_analyze(extraction, extractions)

        with patch.object(analyzer_module, "analyze", side_effect=patched_analyze):
            result = analyze_batch([good, bad])

        assert len(result.successful) == 1
        assert result.successful[0].source == "good.pdf"
        assert len(result.failed) == 1
        assert result.failed[0].source == "bad.pdf"
        assert "simulated failure" in result.failed[0].error

    def test_all_extractions_fail_produces_empty_successful(self):
        """All extractions raise → all in failed, none in successful."""
        extractions = [
            make_extraction("x.pdf", "X"),
            make_extraction("y.pdf", "Y"),
        ]

        import financial_analysis_tool.analyzer as analyzer_module

        with patch.object(analyzer_module, "analyze", side_effect=RuntimeError("boom")):
            result = analyze_batch(extractions)

        assert len(result.successful) == 0
        assert len(result.failed) == 2

    def test_empty_batch_returns_empty_lists(self):
        """Empty batch → empty successful and failed lists."""
        result = analyze_batch([])

        assert result.successful == []
        assert result.failed == []

    def test_comparative_table_is_none_from_analyze_batch(self):
        """BatchResult.comparative_table is None — set by pipeline, not analyze_batch."""
        extractions = [
            make_extraction("a.pdf", "Alpha"),
            make_extraction("b.pdf", "Beta"),
        ]
        result = analyze_batch(extractions)

        assert result.comparative_table is None


# ---------------------------------------------------------------------------
# to_comparative_table() tests
# ---------------------------------------------------------------------------

class TestToComparativeTable:
    def test_two_companies_table_has_two_data_rows(self):
        """Two companies → table has two data rows (beyond header + separator)."""
        results = [
            make_analysis_result("Alpha Inc", "a.pdf"),
            make_analysis_result("Beta Corp", "b.pdf"),
        ]
        table = to_comparative_table(results)
        lines = [l for l in table.strip().splitlines() if l.strip()]

        # header + separator + 2 data rows = 4 lines
        assert len(lines) == 4

    def test_two_companies_table_contains_both_names(self):
        """Table contains both company names."""
        results = [
            make_analysis_result("Alpha Inc", "a.pdf"),
            make_analysis_result("Beta Corp", "b.pdf"),
        ]
        table = to_comparative_table(results)

        assert "Alpha Inc" in table
        assert "Beta Corp" in table


# ---------------------------------------------------------------------------
# pipeline.run() tests (mock ingest + extract)
# ---------------------------------------------------------------------------

class TestPipelineRun:
    def _make_mock_doc(self):
        return MagicMock()

    def test_two_valid_sources_produce_comparative_table(self):
        """Two valid sources → comparative_table is not None."""
        ext_a = make_extraction("a.pdf", "Alpha")
        ext_b = make_extraction("b.pdf", "Beta")

        with (
            patch("financial_analysis_tool.pipeline.ingest", return_value=self._make_mock_doc()),
            patch("financial_analysis_tool.pipeline.extract", side_effect=[ext_a, ext_b]),
        ):
            result = run(["a.pdf", "b.pdf"])

        assert result.comparative_table is not None

    def test_one_valid_source_produces_no_comparative_table(self):
        """One valid source → comparative_table is None."""
        ext_a = make_extraction("a.pdf", "Alpha")

        with (
            patch("financial_analysis_tool.pipeline.ingest", return_value=self._make_mock_doc()),
            patch("financial_analysis_tool.pipeline.extract", return_value=ext_a),
        ):
            result = run(["a.pdf"])

        assert result.comparative_table is None

    def test_one_source_fails_other_succeeds(self):
        """One source fails → it's in failed, other is in successful."""
        ext_good = make_extraction("good.pdf", "GoodCo")

        def ingest_side_effect(source):
            if source == "bad.pdf":
                raise RuntimeError("ingest failed")
            return self._make_mock_doc()

        with (
            patch("financial_analysis_tool.pipeline.ingest", side_effect=ingest_side_effect),
            patch("financial_analysis_tool.pipeline.extract", return_value=ext_good),
        ):
            result = run(["good.pdf", "bad.pdf"])

        assert len(result.successful) == 1
        assert result.successful[0].source == "good.pdf"
        assert len(result.failed) == 1
        assert result.failed[0].source == "bad.pdf"
