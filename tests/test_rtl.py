"""RTL direction tests."""

import pytest

from isis_report_lib import render_html

PAYLOAD = {
    "meta": {"title": "تقرير", "locale": "ar-EG", "direction": "rtl"},
    "layout": {
        "company": {"label": "الشركة", "format_mask": "str", "alignment": "left"},
        "orders": {
            "name": {"label": "الاسم", "format_mask": "str", "alignment": "left"},
            "total": {"label": "الإجمالي", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
        },
    },
    "data": [{"company": "ACME", "orders": [{"name": "أحمد", "total": 1234.5}]}],
}


def test_rtl_sets_dir_and_logical_alignment():
    html = render_html(PAYLOAD)
    assert '<html lang="ar-EG" dir="rtl">' in html
    assert "text-align: start" in html
    assert "text-align: end" in html
    assert "1,234.50" in html
    assert "أحمد" in html


def test_default_direction_is_ltr():
    html = render_html({"meta": {"title": "T"}, "data": []})
    assert '<html lang="en" dir="ltr">' in html


def test_invalid_direction_fails_closed():
    with pytest.raises(ValueError, match="direction"):
        render_html({"meta": {"title": "T", "direction": "sideways"}, "data": []})
