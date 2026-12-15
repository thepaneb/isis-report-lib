"""Structural accessibility checks for the generated HTML (WCAG basics)."""

import re

import pytest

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


def _luminance(color: str) -> float:
    hexpart = color.lstrip("#")
    if len(hexpart) == 3:
        hexpart = "".join(c * 2 for c in hexpart)
    channels = [int(hexpart[index : index + 2], 16) / 255 for index in (0, 2, 4)]
    adjusted = [channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4 for channel in channels]
    return 0.2126 * adjusted[0] + 0.7152 * adjusted[1] + 0.0722 * adjusted[2]


def _contrast(foreground: str, background: str) -> float:
    first, second = _luminance(foreground), _luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize(
    ("label", "foreground", "background"),
    [
        ("body text", "#3b4151", "#ffffff"),
        ("body text on strips", "#3b4151", "#f2f2f2"),
        ("notes", "#646c79", "#ffffff"),
        ("notes on strips", "#646c79", "#f2f2f2"),
        ("table header", "#f1f1f1", "#0A2F46"),
        ("summary text", "#3b4151", "#dce7ee"),
        ("group header", "#3b4151", "#f1f1f1"),
    ],
)
def test_palette_meets_wcag_aa(label, foreground, background):
    """base.jinja keeps WCAG AA contrast (4.5:1) for normal text."""
    assert _contrast(foreground, background) >= 4.5, label
