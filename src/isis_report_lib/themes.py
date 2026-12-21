"""Built-in report themes (brand kits) for ``meta.theme``.

A theme is a small set of presentation tokens: the brand color, the striped-row
and header-contrast colors and the font stack. ``meta.accent_color`` still wins
over the theme's brand color, and ``meta.logo`` stays independent (a logo is a
data URI, not a token).
"""

from __future__ import annotations

from typing import Any

from isis_report_lib.errors import PayloadError

THEME_KEYS = ("brand_color", "strips", "header_contrast", "font")
THEMES: dict[str, dict[str, str]] = {
    "default": {
        "brand_color": "#0a2f46",
        "strips": "#f2f2f2",
        "header_contrast": "#f1f1f1",
        "font": "sans-serif, Arial, Helvetica",
    },
    "mono": {
        "brand_color": "#333333",
        "strips": "#f5f5f5",
        "header_contrast": "#eeeeee",
        "font": "Georgia, 'Times New Roman', serif",
    },
    "forest": {
        "brand_color": "#1b7a3d",
        "strips": "#eef5ef",
        "header_contrast": "#e8f0e9",
        "font": "sans-serif, Arial, Helvetica",
    },
    "sunset": {
        "brand_color": "#b8860b",
        "strips": "#fdf3e3",
        "header_contrast": "#f7ead2",
        "font": "sans-serif, Arial, Helvetica",
    },
    "ocean": {
        "brand_color": "#0b5c8a",
        "strips": "#edf4f8",
        "header_contrast": "#e3eef5",
        "font": "sans-serif, Arial, Helvetica",
    },
    "slate": {
        "brand_color": "#3f4a5c",
        "strips": "#f1f3f6",
        "header_contrast": "#e8ecf1",
        "font": "sans-serif, Arial, Helvetica",
    },
    "midnight": {
        "brand_color": "#1f2a44",
        "strips": "#eef0f6",
        "header_contrast": "#e3e7f2",
        "font": "sans-serif, Arial, Helvetica",
    },
}


def normalize_theme(spec: Any) -> dict[str, str]:
    """Resolve ``meta.theme`` (a built-in name or a token object) to tokens.

    Token objects merge over the ``default`` tokens, so a partial custom theme
    keeps the unspecified defaults.
    """
    if spec is None:
        return {}
    if isinstance(spec, str):
        theme = THEMES.get(spec.strip().lower())
        if theme is None:
            raise PayloadError(f"Unknown theme: {spec!r} (expected one of {sorted(THEMES)})", field="meta.theme")
        return dict(theme)
    if not isinstance(spec, dict):
        raise PayloadError(f"Invalid theme (must be a name or an object): {spec!r}", field="meta.theme")
    unknown = set(spec) - set(THEME_KEYS)
    if unknown:
        raise PayloadError(
            f"Invalid theme keys {sorted(unknown)!r} (expected {list(THEME_KEYS)})", field=f"meta.theme.{sorted(unknown)[0]}"
        )
    tokens: dict[str, str] = dict(THEMES["default"])
    for key, value in spec.items():
        if not isinstance(value, str) or not value.strip():
            raise PayloadError(f"Invalid theme {key} (must be a non-empty string): {value!r}", field=f"meta.theme.{key}")
        if key == "font":
            tokens[key] = value.strip()
        else:
            from isis_report_lib.formatting import _parse_hex_color

            red, green, blue = _parse_hex_color(value, f"theme.{key}")
            tokens[key] = f"#{red:02x}{green:02x}{blue:02x}"
    return tokens
