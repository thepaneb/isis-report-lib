"""Property-based invariants for the public formatting, layout and safety paths."""

import datetime

import pytest

pytest.importorskip("hypothesis")

from hypothesis import given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

from isis_report_lib import format_value, parse_toon, render_html, verify_pdf  # noqa: E402
from isis_report_lib.layout import build_report  # noqa: E402

MASKS = ["str", "int", "float", "date", "percent", "currency", "bool"]
LOCALES = ["pt-BR", "en-US", "ar-EG", "he-IL"]


@given(
    st.one_of(
        st.none(),
        st.booleans(),
        st.integers(min_value=-(10**9), max_value=10**9),
        st.floats(min_value=-(10**9), max_value=10**9, allow_nan=False, allow_infinity=False),
        st.text(max_size=30),
        st.dates(),
        st.datetimes(min_value=datetime.datetime(1900, 1, 1), max_value=datetime.datetime(2100, 1, 1)),
    ),
    st.sampled_from(MASKS),
    st.sampled_from(LOCALES),
)
@settings(max_examples=60, deadline=None)
def test_format_value_always_returns_text(value, mask, locale):
    result = format_value(value, mask, locale=locale)
    assert isinstance(result, str)


@given(st.lists(st.integers(min_value=-1000, max_value=1000), min_size=1, max_size=30))
@settings(max_examples=40, deadline=None)
def test_build_report_preserves_rows_and_totals(values):
    layout = {
        "company": {"label": "Company", "format_mask": "str"},
        "orders": {
            "value": {"label": "Value", "format_mask": "int"},
            "total": {"label": "Total", "format_mask": "int", "aggregate": "sum"},
        },
    }
    data = [{"company": "ACME", "orders": [{"value": value, "total": value} for value in values]}]
    dataset, _ = build_report(data, layout)
    table = dataset["groups"][0]["details"]["orders"]
    assert [row["value"] for row in table["rows"]] == values
    assert table["footer"]["total"] == sum(values)
    assert dataset["summary"]["total"] == sum(values)


@given(st.binary(max_size=4096))
@settings(max_examples=80, deadline=None)
def test_verify_pdf_never_raises_on_untrusted_bytes(data):
    info = verify_pdf(data, b"x" * 32)
    assert isinstance(info.valid, bool)


@given(st.text(max_size=300))
@settings(max_examples=60, deadline=None)
def test_parse_toon_fails_closed_as_value_error(text):
    try:
        parse_toon(text)
    except ValueError:
        pass


@given(st.text(max_size=80))
@settings(max_examples=40, deadline=None)
def test_render_html_escapes_payload_text(title):
    html = render_html({"meta": {"title": title}, "data": []})
    assert "<script>" not in html
