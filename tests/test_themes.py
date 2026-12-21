"""Tests for the built-in report themes (brand kits)."""

import pytest

from isis_report_lib import THEMES, normalize_theme, render_html


def test_normalize_theme_by_name():
    tokens = normalize_theme("Mono")
    assert tokens == THEMES["mono"]
    assert normalize_theme(None) == {}


def test_normalize_theme_object_merges_over_defaults():
    tokens = normalize_theme({"brand_color": "#ABC", "font": "Inter, sans-serif"})
    assert tokens == {**THEMES["default"], "brand_color": "#aabbcc", "font": "Inter, sans-serif"}


@pytest.mark.parametrize(
    ("name", "brand", "strips", "contrast"),
    [
        ("ocean", "#0b5c8a", "#edf4f8", "#e3eef5"),
        ("slate", "#3f4a5c", "#f1f3f6", "#e8ecf1"),
        ("midnight", "#1f2a44", "#eef0f6", "#e3e7f2"),
    ],
)
def test_rust_theme_parity(name, brand, strips, contrast):
    assert THEMES[name] == {
        "brand_color": brand,
        "strips": strips,
        "header_contrast": contrast,
        "font": "sans-serif, Arial, Helvetica",
    }
    assert normalize_theme(name) == THEMES[name]


def test_partial_theme_keeps_default_tokens_in_html():
    html = render_html(
        {
            "meta": {"title": "T", "theme": {"brand_color": "#123456"}},
            "layout": {"v": {"label": "V"}},
            "data": [{"v": 1}],
        }
    )
    assert "--brand-color: #123456" in html
    assert "--light-strips: #f2f2f2" in html
    assert "--header-contrast: #f1f1f1" in html
    assert "--custom-font: sans-serif, Arial, Helvetica" in html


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


def test_theme_preview_renders_every_builtin_theme():
    import runpy
    from pathlib import Path

    example = Path(__file__).resolve().parents[1] / "examples" / "board_pack.py"
    module = runpy.run_path(str(example), run_name="theme_preview_example")
    preview = module["THEME_PREVIEW"]
    for name, tokens in THEMES.items():
        payload = {**preview, "meta": {**preview["meta"], "theme": name}}
        html = render_html(payload)
        assert f"--brand-color: {tokens['brand_color']}" in html
        assert f"--light-strips: {tokens['strips']}" in html
