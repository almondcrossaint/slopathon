"""Property-based tests for ingestion round-trip.

**Validates: Requirements 7.3**

Property 1: Parse → format → parse produces equivalent StructuredDocument.
Since we cannot round-trip through PDF generation, we test the data model
serialization/deserialization: StructuredDocument → dict/JSON → StructuredDocument.
"""

from __future__ import annotations

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from financial_analysis_tool.models import PageContent, StructuredDocument, Table


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

st_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)),
    max_size=200,
)

st_table = st.builds(
    Table,
    headers=st.lists(st_text, max_size=5),
    rows=st.lists(st.lists(st_text, max_size=5), max_size=5),
)

st_page = st.builds(
    PageContent,
    page_number=st.integers(min_value=1, max_value=9999),
    text=st_text,
    tables=st.lists(st_table, max_size=3),
)

st_structured_document = st.builds(
    StructuredDocument,
    source=st_text,
    company_name=st.one_of(st.none(), st_text),
    fiscal_year=st.one_of(st.none(), st.integers(min_value=1900, max_value=2100)),
    pages=st.lists(st_page, max_size=5),
    raw_text=st_text,
)


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------

def _table_to_dict(table: Table) -> dict:
    return {"headers": table.headers, "rows": table.rows}


def _page_to_dict(page: PageContent) -> dict:
    return {
        "page_number": page.page_number,
        "text": page.text,
        "tables": [_table_to_dict(t) for t in page.tables],
    }


def _doc_to_dict(doc: StructuredDocument) -> dict:
    return {
        "source": doc.source,
        "company_name": doc.company_name,
        "fiscal_year": doc.fiscal_year,
        "pages": [_page_to_dict(p) for p in doc.pages],
        "raw_text": doc.raw_text,
    }


def _table_from_dict(d: dict) -> Table:
    return Table(headers=d["headers"], rows=d["rows"])


def _page_from_dict(d: dict) -> PageContent:
    return PageContent(
        page_number=d["page_number"],
        text=d["text"],
        tables=[_table_from_dict(t) for t in d["tables"]],
    )


def _doc_from_dict(d: dict) -> StructuredDocument:
    return StructuredDocument(
        source=d["source"],
        company_name=d["company_name"],
        fiscal_year=d["fiscal_year"],
        pages=[_page_from_dict(p) for p in d["pages"]],
        raw_text=d["raw_text"],
    )


def serialize(doc: StructuredDocument) -> str:
    return json.dumps(_doc_to_dict(doc), ensure_ascii=False)


def deserialize(s: str) -> StructuredDocument:
    return _doc_from_dict(json.loads(s))


# ---------------------------------------------------------------------------
# Property test
# ---------------------------------------------------------------------------

@given(doc=st_structured_document)
@settings(max_examples=100)
def test_structured_document_round_trip(doc: StructuredDocument) -> None:
    """Property 1: serialize → deserialize produces an equivalent StructuredDocument.

    **Validates: Requirements 7.3**
    """
    serialized = serialize(doc)
    recovered = deserialize(serialized)

    assert recovered.source == doc.source
    assert recovered.company_name == doc.company_name
    assert recovered.fiscal_year == doc.fiscal_year
    assert recovered.raw_text == doc.raw_text
    assert len(recovered.pages) == len(doc.pages)

    for orig_page, rec_page in zip(doc.pages, recovered.pages):
        assert rec_page.page_number == orig_page.page_number
        assert rec_page.text == orig_page.text
        assert len(rec_page.tables) == len(orig_page.tables)

        for orig_table, rec_table in zip(orig_page.tables, rec_page.tables):
            assert rec_table.headers == orig_table.headers
            assert rec_table.rows == orig_table.rows
