"""Pipeline orchestration for the Financial Analysis Tool.

Chains Report_Ingester → Financial_Extractor → Analyzer → Report_Generator
for a batch of document sources.
"""

from __future__ import annotations

from financial_analysis_tool.analyzer import analyze
from financial_analysis_tool.extractor import extract
from financial_analysis_tool.ingester import ingest
from financial_analysis_tool.models import AnalysisResult, BatchResult, FailedDocument
from financial_analysis_tool.report_generator import to_comparative_table


def run(sources: list[str]) -> BatchResult:
    """Run the full analysis pipeline over a list of document sources.

    Each source is processed independently through:
        ingest → extract → analyze

    Per-document failures are isolated and collected as FailedDocument entries
    without interrupting the remaining documents (Requirement 8.3).

    When two or more documents succeed, a comparative summary table is attached
    to the BatchResult (Requirement 8.4).

    Args:
        sources: File paths or URLs pointing to annual report PDFs.

    Returns:
        BatchResult with successful AnalysisResult entries, failed entries,
        and an optional comparative Markdown table.
    """
    successful: list[AnalysisResult] = []
    failed: list[FailedDocument] = []

    for source in sources:
        try:
            doc = ingest(source)
            extraction = extract(doc)
            result = analyze(extraction)
            successful.append(result)
        except Exception as e:
            failed.append(FailedDocument(source=source, error=str(e)))

    comparative_table = to_comparative_table(successful) if len(successful) >= 2 else None

    return BatchResult(
        successful=successful,
        failed=failed,
        comparative_table=comparative_table,
    )
