"""Structural accessibility checks for the generated HTML (WCAG basics)."""

import re

from isis_report_lib import render_html

PIXEL = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

PAYLOAD = {
    "meta": {"title": "A11y", "sub_title": "Check", "locale": "en-US", "company": "ACME", "logo": PIXEL},
    "sections": [
        {"type": "text", "title": "Intro", "paragraphs": ["Hello."]},
        {
            "type": "table",
            "title": "Sales",
            "layout": {
                "company": {"label": "Company"},
                "items": {
                    "qty": {"label": "Qty", "format_mask": "int", "spanner": "Amounts"},
                    "price": {"label": "Price", "format_mask": "float", "spanner": "Amounts"},
                    "status": {"label": "Status"},
                },
            },
            "data": [{"company": "ACME", "items": [{"qty": 1, "price": 2.5, "status": "ok"}]}],
        },
        {"type": "chart", "title": "Trend", "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20]}},
        {"type": "chart", "title": "Share", "chart": {"kind": "pie", "labels": ["A", "B"], "values": [1, 2]}},
        {"type": "kpi", "title": "Totals", "items": [{"label": "Orders", "value": 42}]},
    ],
}


def _tags(html: str, name: str) -> list[str]:
    return re.findall(rf"<{name}\b[^>]*>", html)


def test_generated_html_is_structurally_accessible():
    html = render_html(PAYLOAD)
    assert re.search(r'<html lang="[^"]+" dir="(ltr|rtl)">', html)
    assert "<title>" in html
    assert html.count("<main") == 1
    # Every inline SVG (charts, sparkline, logo) has an accessible name.
    for svg in _tags(html, "svg"):
        assert "aria-label=" in svg, svg
    # Header cells are either scoped or decorative.
    headers = _tags(html, "th")
    assert headers
    for header in headers:
        assert "scope=" in header or 'aria-hidden="true"' in header, header
    # Images always carry alt text.
    for image in _tags(html, "img"):
        assert "alt=" in image, image


def test_heading_levels_do_not_skip():
    html = render_html(PAYLOAD)
    levels = [int(level) for level in re.findall(r"<h([1-6])\b", html)]
    assert levels
    previous = 0
    for level in levels:
        assert level <= previous + 1, levels
        previous = level


def test_spanner_header_cells_are_accessible():
    html = render_html(PAYLOAD)
    assert '<th colspan="2" scope="colgroup">Amounts</th>' in html
    assert '<th aria-hidden="true"></th>' in html
