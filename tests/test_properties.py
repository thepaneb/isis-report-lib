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


FAST_LOCALES = ["pt-BR", "en-US", "en-IN", "de-DE", "fr-FR", "ja-JP", "ar-SA", "af", "ru-RU", "hi-IN"]


@pytest.mark.parametrize("locale", FAST_LOCALES)
@settings(max_examples=60, deadline=None)
@given(
    st.one_of(
        st.integers(min_value=-(10**12), max_value=10**12),
        st.floats(min_value=-(10**12), max_value=10**12, allow_nan=False, allow_infinity=False),
        st.decimals(min_value=-(10**6), max_value=10**6, places=3, allow_nan=False, allow_infinity=False),
    )
)
def test_fast_number_matches_babel(locale, value):
    """The fast numeric path is byte-identical to Babel for the default patterns."""
    from babel.numbers import format_decimal

    from isis_report_lib.formatting import (
        _FLOAT_PATTERN,
        _INT_PATTERN,
        _PERCENT_PATTERN,
        _fast_number,
        _locale,
        _number_pattern,
        normalize_locale,
    )

    normalized = normalize_locale(locale)
    loc = _locale(normalized)
    for pattern, raw in (
        (_INT_PATTERN, int(value)),
        (_FLOAT_PATTERN, float(value)),
        (_PERCENT_PATTERN, float(value)),
    ):
        fast = _fast_number(raw, pattern, normalized)
        if fast is None:
            continue
        assert fast == format_decimal(raw, format=_number_pattern(pattern), locale=loc), (pattern, raw)


@given(
    row=st.dictionaries(
        st.text(alphabet=st.characters(min_codepoint=32, max_codepoint=126), min_size=1, max_size=8),
        st.one_of(st.integers(), st.floats(allow_nan=False, allow_infinity=False), st.text(max_size=10), st.none()),
        min_size=1,
        max_size=5,
    )
)
def test_csv_rows_round_trip(row):
    import csv
    import io

    from isis_report_lib.exporting import Column, Table, render_csv

    columns = [Column(key=key, label=key) for key in row]
    text = render_csv([Table(key="t", columns=columns, rows=[row])], [], {})
    lines = list(csv.reader(io.StringIO(text)))
    assert lines[0] == ["# table: t"]
    assert len(lines) == 3  # comment + header + one record
    assert len(lines[1]) == len(columns)
    assert len(lines[2]) == len(columns)


@given(value=st.text())
def test_markdown_cells_escape_pipes(value):
    from isis_report_lib.exporting.markdown import _md_cell

    cell = _md_cell(value)
    assert "\n" not in cell and "\r" not in cell
    assert "|" not in cell.replace("\\|", "")


@given(payload=st.binary(max_size=64))
def test_normalize_pdf_dates_is_idempotent(payload):
    from isis_report_lib.pdf_processing.postprocess import _normalize_pdf_dates

    once = _normalize_pdf_dates(payload)
    assert _normalize_pdf_dates(once) == once


@given(cids=st.sets(st.integers(min_value=0, max_value=65535), max_size=50))
def test_cid_set_bytes_matches_membership(cids):
    from isis_report_lib.pdf_processing.compliance import _cid_set_bytes

    data = _cid_set_bytes(cids)
    assert len(data) == (1 if not cids else max(cids) // 8 + 1)
    for cid in cids:
        assert data[cid // 8] & (1 << (7 - cid % 8))
    assert sum(bin(byte).count("1") for byte in data) == len(cids)


@given(password=st.text())
def test_normalize_encryption_is_total(password):
    from isis_report_lib.pdf_processing.encryption import _normalize_encryption

    try:
        spec = _normalize_encryption({"user_password": password})
    except ValueError:
        return
    assert isinstance(spec, dict)


@given(blob=st.binary(max_size=200))
def test_pdf_text_is_total(blob):
    from isis_report_lib.pdf_processing.common import _pdf_text

    assert isinstance(_pdf_text(blob), str)


@given(
    options=st.dictionaries(
        st.text(max_size=10),
        st.one_of(st.integers(), st.text(max_size=10), st.lists(st.integers(), max_size=3), st.none(), st.booleans()),
        max_size=4,
    )
)
def test_normalize_xlsx_options_is_total(options):
    from isis_report_lib.exporting.xlsx import _normalize_xlsx_options

    try:
        normalized = _normalize_xlsx_options(options)
    except ValueError:
        return
    assert isinstance(normalized, dict)
