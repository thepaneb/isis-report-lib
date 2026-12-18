"""Tests for the built-in report themes (brand kits)."""

import pytest

from isis_report_lib import THEMES, normalize_theme, render_html


def test_normalize_theme_by_name():
    tokens = normalize_theme("Mono")
    assert tokens == THEMES["mono"]
    assert normalize_theme(None) == {}


def test_normalize_theme_object():
    tokens = normalize_theme({"brand_color": "#ABC", "font": "Inter, sans-serif"})
    assert tokens == {"brand_color": "#aabbcc", "font": "Inter, sans-serif"}


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ("nope", "Unknown theme"),
        (42, "must be a name or an object"),
        ({"accent": "#fff"}, "Invalid theme keys"),
        ({"brand_color": "red"}, "theme.brand_color"),
        ({"font": ""}, "must be a non-empty string"),
    ],
)
def test_normalize_theme_errors(spec, message):
    with pytest.raises(ValueError, match=message):
        normalize_theme(spec)


def test_theme_reaches_the_html():
    html = render_html({"meta": {"title": "T", "theme": "forest"}, "layout": {"v": {"label": "V"}}, "data": [{"v": 1}]})
    assert "--brand-color: #1b7a3d" in html
    assert "Georgia" not in html
    overridden = render_html(
        {
            "meta": {"title": "T", "theme": "mono", "accent_color": "#123456"},
            "layout": {"v": {"label": "V"}},
            "data": [{"v": 1}],
        }
    )
    assert "--brand-color: #123456" in overridden


def test_theme_reaches_the_xlsx():
    import io

    from openpyxl import load_workbook

    from isis_report_lib import generate_xlsx

    payload = {"meta": {"title": "T", "theme": "forest"}, "layout": {"v": {"label": "V"}}, "data": [{"v": 1}]}
    sheet = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    assert sheet["A2"].fill.fgColor.rgb.upper() == "FF1B7A3D"
