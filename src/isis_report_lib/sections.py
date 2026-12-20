"""Registry of custom section types for composed documents.

Third-party section types are registered in operator code through
:func:`register_section` or declared as ``isis_report_lib.sections`` entry
points. Payloads only reference a registered type name; they never provide
callables.

A renderer receives the raw section dict and returns HTML. The output always
goes through the allow-list sanitizer (:func:`isis_report_lib.sanitize.sanitize_html`)
before reaching the template, so scripts, event handlers, styles and network
references are dropped. In the other exports the sanitized HTML is flattened
to text like the built-in ``html`` section.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from isis_report_lib.errors import PayloadError
from isis_report_lib.sanitize import sanitize_html

BUILTIN_SECTIONS = frozenset({"table", "text", "kpi", "chart", "crosstab", "image", "toc", "html"})
_SECTION_NAME = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")

_CUSTOM_SECTIONS: dict[str, Callable[[dict[str, Any]], str]] = {}
_plugins_loaded = False


def register_section(name: str, renderer: Any) -> None:
    """Register a custom section ``type`` (built-in names cannot be overridden).

    ``renderer`` is called as ``renderer(section)`` with the raw section dict
    and must return an HTML string. That HTML is sanitized with the allow-list
    before rendering. The name must be a lowercase slug (letters, digits, ``_``
    or ``-``, starting with a letter).
    """
    if not isinstance(name, str) or not name.strip():
        raise PayloadError(f"Invalid section name (must be a non-empty string): {name!r}", field="name")
    clean = name.strip()
    if not _SECTION_NAME.fullmatch(clean):
        raise PayloadError(
            f"Invalid section name {name!r} (use lowercase letters, digits, '_' or '-', starting with a letter)",
            field="name",
        )
    if clean in BUILTIN_SECTIONS:
        raise PayloadError(f"Cannot override the built-in section {clean!r}", field="name")
    if not callable(renderer):
        raise PayloadError(f"Invalid section renderer (must be callable): {renderer!r}", field="renderer")
    _CUSTOM_SECTIONS[clean] = renderer


def _load_section_plugins() -> None:
    """Load ``isis_report_lib.sections`` entry points once (broken ones are skipped)."""
    global _plugins_loaded
    if _plugins_loaded:
        return
    _plugins_loaded = True
    from importlib.metadata import entry_points

    try:
        entries = entry_points(group="isis_report_lib.sections")
    except Exception:  # noqa: BLE001 - packaging metadata is optional
        return
    for entry in entries:
        try:
            renderer = entry.load()
        except Exception:  # noqa: BLE001, S112 - a broken plugin must not break reports
            continue
        try:
            register_section(entry.name, renderer)
        except ValueError:
            continue


def available_sections() -> dict[str, Any]:
    """Custom section types registered in code or through ``isis_report_lib.sections`` entry points."""
    _load_section_plugins()
    return dict(_CUSTOM_SECTIONS)


def render_custom_section(name: str, section: dict[str, Any]) -> str | None:
    """Render a registered custom section as sanitized HTML, or ``None`` when unknown."""
    _load_section_plugins()
    renderer = _CUSTOM_SECTIONS.get(name)
    if renderer is None:
        return None
    rendered = renderer(section)
    if not isinstance(rendered, str):
        raise PayloadError(f"Section renderer for {name!r} must return an HTML string", field="section")
    return str(sanitize_html(rendered))
