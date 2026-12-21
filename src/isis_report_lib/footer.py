"""Per-page PDF footer configuration from ``meta.footer`` or ``layout.$footer``.

The footer is rendered by the PDF backends on every page. When it is not set,
the existing printed-at/page/brand footer is unchanged. A footer can provide
static text (keeping newlines as separate lines) and optionally one field read
from the first record, formatted with the report locale/currency and the field's
usual ``fmt`` options (``format_mask``, ``timezone``, ``rounding``,
``substitutions`` and ``missing_text``).
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from isis_report_lib.errors import LayoutError, PayloadError, ReportError

_FOOTER_FIELD_OPTIONS = ("format_mask", "timezone", "rounding", "substitutions", "missing_text")


def _error_type(field: str) -> type[ReportError]:
    return LayoutError if field.startswith("layout.") else PayloadError


def normalize_footer_spec(raw: Any, field: str) -> dict[str, Any]:
    """Validate a footer string/object and return its normalized config.

    Raises :class:`PayloadError` for ``meta.footer`` or :class:`LayoutError`
    for ``layout.$footer`` with the offending dotted field path.
    """
    error_cls = _error_type(field)
    if isinstance(raw, str):
        if not raw.strip():
            raise error_cls("Invalid footer (must be a non-empty string)", field=field)
        return {"text": raw, "field": None}
    if not isinstance(raw, dict):
        raise error_cls(f"Invalid footer (must be a string or an object): {type(raw).__name__}", field=field)
    unknown = sorted(key for key in raw if key not in ("text", "field"))
    if unknown:
        raise error_cls(f"Unknown footer key(s): {', '.join(unknown)}", field=f"{field}.{unknown[0]}")
    text = raw.get("text", "")
    if not isinstance(text, str):
        raise error_cls("Invalid footer.text (must be a string)", field=f"{field}.text")
    raw_field = raw.get("field")
    field_spec: dict[str, Any] | None = None
    if raw_field is not None:
        if isinstance(raw_field, str):
            field_name = raw_field.strip()
            if not field_name:
                raise error_cls("Invalid footer.field (must be a non-empty field name)", field=f"{field}.field")
            field_spec = {"name": field_name}
        elif isinstance(raw_field, dict):
            allowed = {"name", *_FOOTER_FIELD_OPTIONS}
            unknown_field = sorted(key for key in raw_field if key not in allowed)
            if unknown_field:
                raise error_cls(
                    f"Unknown footer.field key(s): {', '.join(unknown_field)}",
                    field=f"{field}.field.{unknown_field[0]}",
                )
            configured_name = raw_field.get("name")
            if not isinstance(configured_name, str) or not configured_name.strip():
                raise error_cls("Invalid footer.field.name (must be a non-empty field name)", field=f"{field}.field.name")
            format_mask = raw_field.get("format_mask")
            if format_mask is not None and (not isinstance(format_mask, str) or not format_mask.strip()):
                raise error_cls(
                    "Invalid footer.field.format_mask (must be a non-empty string)",
                    field=f"{field}.field.format_mask",
                )
            field_spec = {**raw_field, "name": configured_name.strip()}
        else:
            raise error_cls("Invalid footer.field (must be a field name or an object)", field=f"{field}.field")
    if not text.strip() and field_spec is None:
        raise error_cls("Invalid footer (must include text or a field)", field=field)
    return {"text": text, "field": field_spec}


def _iter_layout_fields(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if isinstance(node.get("name"), str) and "format_mask" in node:
            yield node
        for value in node.values():
            yield from _iter_layout_fields(value)
    elif isinstance(node, list):
        for value in node:
            yield from _iter_layout_fields(value)


def _find_layout_field(layout: Any, name: str) -> dict[str, Any] | None:
    for field_def in _iter_layout_fields(layout):
        if field_def.get("name") == name:
            return field_def
    return None


def _first_record(dataset: dict[str, Any]) -> dict[str, Any]:
    groups = dataset.get("groups")
    if isinstance(groups, list) and groups:
        first = groups[0]
        if isinstance(first, dict) and isinstance(first.get("fields"), dict):
            return first["fields"]
    for section in dataset.get("sections", []) or []:
        if isinstance(section, dict) and isinstance(section.get("dataset"), dict):
            record = _first_record(section["dataset"])
            if record:
                return record
    return {}


def _resolve_field(
    spec: dict[str, Any],
    field_path: str,
    layout: Any,
    dataset: dict[str, Any],
) -> dict[str, Any]:
    from isis_report_lib.layout.fields import format_field

    name = spec["name"]
    base = _find_layout_field(layout, name) or _find_layout_field(dataset, name) or {}
    overrides = {key: value for key, value in spec.items() if key != "name"}
    try:
        return format_field(name, {**base, **overrides})
    except ReportError as error:
        error_cls = _error_type(field_path)
        suffix = error.field.rsplit(".", 1)[-1] if error.field else None
        mapped = f"{field_path}.{suffix}" if suffix and suffix != name else field_path
        raise error_cls(str(error), field=mapped) from None


def _resolve_footer(
    spec: dict[str, Any],
    field_path: str,
    layout: Any,
    dataset: dict[str, Any],
    meta: dict[str, Any],
) -> dict[str, Any] | None:
    from isis_report_lib.formatting import DEFAULT_LOCALE, format_value

    text = spec["text"]
    field_spec = spec.get("field")
    if field_spec is not None:
        field_def = _resolve_field(field_spec, f"{field_path}.field", layout, dataset)
        record = _first_record(dataset)
        value = record.get(field_spec["name"])
        try:
            formatted = format_value(
                value,
                field_def["format_mask"],
                locale=meta.get("locale") or DEFAULT_LOCALE,
                currency=meta.get("currency"),
                field=field_def,
                markdown=False,
            )
        except ReportError as error:
            error_cls = _error_type(field_path)
            mapped: str | None
            if error.field and error.field.startswith(f"layout.{field_spec['name']}."):
                suffix = error.field.rsplit(".", 1)[-1]
                mapped = f"{field_path}.field.{suffix}"
            elif error.field == f"layout.{field_spec['name']}":
                mapped = f"{field_path}.field"
            else:
                mapped = error.field
            raise error_cls(str(error), field=mapped) from None
        name = field_spec["name"]
        if "{value}" in text:
            text = text.replace("{value}", formatted)
        elif f"{{{name}}}" in text:
            text = text.replace(f"{{{name}}}", formatted)
        else:
            text = text + formatted
    lines = text.splitlines()
    if not lines:
        return None
    return {"text": text, "lines": lines}


def configure_footer(
    meta: dict[str, Any],
    layout: Any,
    dataset: dict[str, Any],
    layout_raw: Any = None,
) -> None:
    """Resolve ``meta.footer``/``layout.$footer`` into ``meta["footer"]``."""
    meta_footer = meta.get("footer")
    layout_footer = layout_raw.get("$footer") if isinstance(layout_raw, dict) else None
    if meta_footer is not None and layout_footer is not None:
        raise PayloadError(
            "Footer cannot be set in both meta.footer and layout.$footer; use one",
            field="meta.footer",
        )
    if meta_footer is not None:
        field_path = "meta.footer"
        raw = meta_footer
    elif layout_footer is not None:
        field_path = "layout.$footer"
        raw = layout_footer
    else:
        meta.pop("footer", None)
        return
    spec = normalize_footer_spec(raw, field_path)
    resolved = _resolve_footer(spec, field_path, layout, dataset, meta)
    if resolved is None:
        meta.pop("footer", None)
    else:
        meta["footer"] = resolved
