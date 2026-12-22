"""Normalization helpers for user-provided options.

These helpers centralize field-aware validation for option shapes shared by
adapters (MCP/CLI/API-facing helpers). They do not perform I/O.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from isis_report_lib.errors import PayloadError


def normalize_template_name(value: Any, *, field: str = "template_name", default: str = "tabular.jinja") -> str:
    """Return a non-empty template name, falling back to ``default``."""
    if value is None:
        value = default
    if not isinstance(value, str):
        raise PayloadError(f"Invalid {field} (must be a string)", field=field)
    name = value.strip() or default
    return name


def normalize_template_dir(value: Any, *, field: str = "template_dir") -> str | None:
    """Return a normalized template directory path or ``None``."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise PayloadError(f"Invalid {field} (must be a string)", field=field)
    normalized = value.strip()
    return normalized or None


def normalize_template_options(arguments: dict[str, Any]) -> tuple[str, str | None]:
    """Normalize template selection arguments used by MCP/validation flows."""
    template_name = normalize_template_name(arguments.get("template_name"))
    template_dir = normalize_template_dir(arguments.get("template_dir"))
    return template_name, template_dir


def normalize_bool_option(value: Any, *, field: str, default: bool = False) -> bool:
    """Return a boolean option with a field-aware type error."""
    if value is None:
        return default
    if not isinstance(value, bool):
        raise PayloadError(f"Invalid {field} (must be a boolean)", field=field)
    return value


def normalize_positive_int_option(value: Any, *, field: str) -> int:
    """Return a positive integer option with a field-aware type error."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise PayloadError(f"Invalid {field} (must be a positive integer)", field=field)
    return value


def normalize_limit_options(arguments: dict[str, Any], *, keys: tuple[str, ...] = ("max_rows", "max_bytes")) -> dict[str, int]:
    """Normalize optional positive integer limit arguments."""
    limits: dict[str, int] = {}
    for key in keys:
        value = arguments.get(key)
        if value is None:
            continue
        limits[key] = normalize_positive_int_option(value, field=key)
    return limits


def normalize_render_options(arguments: dict[str, Any]) -> dict[str, Any]:
    """Normalize MCP render_html options."""
    template_name, template_dir = normalize_template_options(arguments)
    return {
        "template_dir": template_dir,
        "template_name": template_name,
        "inline_css": normalize_bool_option(arguments.get("inline_css"), field="inline_css", default=False),
        "interactive": normalize_bool_option(arguments.get("interactive"), field="interactive", default=False),
    }


def template_dir_error_field(template_dir: str | None) -> str:
    """Return the field name for a template-dir-related TemplateError."""
    if template_dir is not None and not Path(template_dir).is_dir():
        return "template_dir"
    return "template_name"
