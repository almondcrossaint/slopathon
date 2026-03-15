"""Streamlit UI for the Financial Analysis Tool."""

from __future__ import annotations

import tempfile
import os

import streamlit as st

from financial_analysis_tool.ingester import ingest
from financial_analysis_tool.extractor import extract
from financial_analysis_tool.analyzer import analyze
from financial_analysis_tool.report_generator import to_markdown, to_json, to_comparative_table
from financial_analysis_tool.models import AnalysisResult, IngestionError


st.set_page_config(
    page_title="Financial Analysis Tool",
    page_icon="📊",
    layout="wide",
)


def _metric_val(mv) -> str:
    if mv.available and mv.value is not None:
        unit = f" {mv.unit}" if mv.unit else ""
        return f"₹{mv.value:,.2f}{unit}"
    return "N/A"


def _ratio_val(rv) -> str:
    if rv.computable and rv.value is not None:
        return f"{rv.value:.4f}"
    return f"N/A — {rv.uncomputable_reason or ''}"


def _render_result(result: AnalysisResult) -> None:
    m = result.metrics

    st.markdown(f"**Company:** {result.company_name or 'Unknown'}  |  **Fiscal Year:** {result.fiscal_year or 'N/A'}")

    # Metrics + Ratios side by side
    col_m, col_r = st.columns(2)

    with col_m:
        st.markdown("#### Financial Metrics")
        metric_fields = [
            ("Revenue", m.revenue),
            ("Gross Profit", m.gross_profit),
            ("Operating Income", m.operating_income),
            ("Net Income", m.net_income),
            ("Total Assets", m.total_assets),
            ("Total Liabilities", m.total_liabilities),
            ("Shareholders Equity", m.shareholders_equity),
            ("Operating Cash Flow", m.operating_cash_flow),
            ("Investing Cash Flow", m.investing_cash_flow),
            ("Financing Cash Flow", m.financing_cash_flow),
            ("EPS", m.eps),
            ("Dividends Per Share", m.dividends_per_share),
        ]
        for label, mv in metric_fields:
            st.metric(label, _metric_val(mv))

    with col_r:
        st.markdown("#### Financial Ratios")
        ratio_fields = [
            ("Current Ratio", result.current_ratio),
            ("Quick Ratio", result.quick_ratio),
            ("ROE", result.roe),
            ("ROA", result.roa),
            ("Net Profit Margin", result.net_profit_margin),
            ("Debt / Equity", result.debt_to_equity),
            ("Interest Coverage", result.interest_coverage),
        ]
        for label, rv in ratio_fields:
            st.metric(label, _ratio_val(rv))

    # YoY changes
    if result.yoy_changes:
        st.markdown("#### Year-over-Year Changes")
        import pandas as pd
        rows = [
            {
                "Metric": c.metric_name,
                "From": c.from_year,
                "To": c.to_year,
                "% Change": f"{c.percentage_change:.2f}%" if c.percentage_change is not None else "N/A",
            }
            for c in result.yoy_changes
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # Trend flags
    if result.trend_flags:
        st.markdown("#### Trend Flags")
        for tf in result.trend_flags:
            icon = "📈" if tf.direction == "growth" else "📉"
            st.markdown(f"{icon} **{tf.metric_name}** — {tf.direction} for {tf.consecutive_years} consecutive years")

    # Qualitative
    if result.mda_summary:
        with st.expander("MD&A Summary"):
            st.write(result.mda_summary)

    if result.top_risk_factors:
        with st.expander("Top Risk Factors"):
            for i, risk in enumerate(result.top_risk_factors, 1):
                st.markdown(f"{i}. {risk}")

    # Downloads
    st.markdown("#### Export")
    dl_col1, dl_col2 = st.columns(2)
    with dl_col1:
        st.download_button(
            "Download JSON",
            data=to_json(result),
            file_name=f"{result.company_name or 'report'}.json",
            mime="application/json",
        )
    with dl_col2:
        st.download_button(
            "Download Markdown",
            data=to_markdown(result),
            file_name=f"{result.company_name or 'report'}.md",
            mime="text/markdown",
        )


# ── Page layout ──────────────────────────────────────────────────────────────

st.title("📊 Financial Analysis Tool")
st.caption("Upload annual report PDFs or provide URLs to analyze financial data.")

st.subheader("Add Reports")
col1, col2 = st.columns(2)

with col1:
    uploaded_files = st.file_uploader(
        "Upload PDF files",
        type=["pdf"],
        accept_multiple_files=True,
    )

with col2:
    url_input = st.text_area(
        "Or enter URLs (one per line)",
        placeholder="https://example.com/annual-report.pdf",
        height=120,
    )

run_btn = st.button("Analyze", type="primary", use_container_width=True)

if run_btn:
    sources: list[tuple[str, str]] = []
    tmp_paths: list[str] = []

    for f in uploaded_files or []:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        tmp.write(f.read())
        tmp.close()
        tmp_paths.append(tmp.name)
        sources.append((tmp.name, f.name))

    for line in (url_input or "").splitlines():
        url = line.strip()
        if url:
            sources.append((url, url))

    if not sources:
        st.warning("Please upload at least one PDF or enter a URL.")
    else:
        results: list[tuple[str, AnalysisResult]] = []
        failures: list[tuple[str, str]] = []

        progress = st.progress(0, text="Analyzing...")
        for i, (src, label) in enumerate(sources):
            progress.progress(i / len(sources), text=f"Processing {label}...")
            try:
                doc = ingest(src)
                extraction = extract(doc)
                result = analyze(extraction)
                results.append((label, result))
            except IngestionError as e:
                failures.append((label, f"Ingestion error: {e.reason}"))
            except Exception as e:
                failures.append((label, str(e)))

        progress.progress(1.0, text="Done.")

        for p in tmp_paths:
            try:
                os.unlink(p)
            except OSError:
                pass

        if failures:
            st.error(f"{len(failures)} document(s) failed.")
            for name, err in failures:
                with st.expander(f"❌ {name}"):
                    st.code(err)

        if results:
            st.success(f"Analyzed {len(results)} document(s).")

            if len(results) >= 2:
                st.subheader("Comparative Summary")
                st.markdown(to_comparative_table([r for _, r in results]))

            tabs = st.tabs([label for label, _ in results])
            for tab, (label, result) in zip(tabs, results):
                with tab:
                    _render_result(result)
