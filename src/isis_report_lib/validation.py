"""Payload limits, quota checks and validation summaries."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from isis_report_lib.errors import PayloadError, QuotaExceededError, ReportError
from isis_report_lib.logging_utils import log_value

_LIMIT_KEYS = ("max_rows", "max_bytes")

# Operator-level safety net. Payload ``meta.limits`` may only tighten these;
# set ``limits={}`` on the API (CLI ``--unlimited``) to opt out.
DEFAULT_LIMITS: dict[str, int] = {"max_rows": 1_000_000, "max_bytes": 64 * 1024 * 1024}


def _normalize_limits(limits: Any) -> dict[str, int]:
    """Validate ``meta.limits`` (fail closed: unknown keys and non-positive ints raise)."""
    if not isinstance(limits, dict):
        raise PayloadError("Invalid meta.limits (must be an object)", field="meta.limits")
    for key in limits:
        if key not in _LIMIT_KEYS:
            raise PayloadError("Unknown meta.limits key (expected max_rows|max_bytes)", field=f"meta.limits.{key}")
    out: dict[str, int] = {}
    for key in _LIMIT_KEYS:
        value = limits.get(key)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise PayloadError(f"Invalid meta.limits.{key} (must be a positive integer)", field=f"meta.limits.{key}")
        out[key] = value
    return out


def _effective_limits(operator: dict[str, int], payload: dict[str, int] | None) -> dict[str, int]:
    """Merge operator caps with payload limits: payload values may only tighten."""
    effective = dict(operator)
    for key, value in (payload or {}).items():
        if key in effective:
            effective[key] = min(effective[key], value)
        else:
            effective[key] = value
    return effective


def normalize_limits(limits: dict[str, Any] | None) -> dict[str, int]:
    """Validate a limits mapping (operator cap or payload ``meta.limits``).

    Unknown keys and non-positive integers raise ``ValueError``; ``None`` or
    ``{}`` mean "no limits".
    """
    if limits is None:
        return {}
    return _normalize_limits(limits)


def check_quotas(payload: dict[str, Any], limits: dict[str, int] | None = None) -> None:
    """Raise ``QuotaExceededError`` when ``payload`` exceeds the limits.

    ``limits`` is the operator cap (default: ``DEFAULT_LIMITS``; ``{}`` disables
    it, partial mappings are merged over the defaults). The payload's
    ``meta.limits`` may only tighten the result.
    """
    if not isinstance(payload, dict):
        raise PayloadError(f"Invalid payload (must be an object): {type(payload).__name__}", field="payload")
    if limits is None:
        operator = dict(DEFAULT_LIMITS)
    else:
        normalized = normalize_limits(limits)
        operator = {**DEFAULT_LIMITS, **normalized} if normalized else {}
    meta = payload.get("meta")
    payload_limits = normalize_limits(meta.get("limits")) if isinstance(meta, dict) and meta.get("limits") is not None else {}
    _check_payload_quotas(payload, _effective_limits(operator, payload_limits))


def validate_payload(payload: Any) -> dict[str, Any]:
    """Validate a payload fully and return it normalized.

    Runs the same preparation as the generators (envelope, layout, sections and
    field rules, no rendering or browser) and raises ``PayloadError`` (a
    ``ValueError``) when it is invalid. Quotas are a separate check
    (:func:`check_quotas`).
    """
    from isis_report_lib.api import _normalize_payload
    from isis_report_lib.service import prepare_report

    try:
        normalized = _normalize_payload(payload)
    except (TypeError, ValueError) as error:
        raise PayloadError(f"Invalid payload: {error}", field=getattr(error, "field", None)) from None
    prepare_report(normalized)
    return normalized


def validate_payload_summary(payload: Any, limits: dict[str, int] | None = None) -> dict[str, Any]:
    """Validate a payload and return a JSON-safe summary of its prepared shape.

    Runs the same preparation and quotas as the generators (no rendering,
    network or browser) and raises ``PayloadError`` (or another ``ReportError``)
    when it is invalid. The summary carries ``valid``, ``title``, the effective
    ``locale``, each table's ``key``/``rows``/``columns`` and the ``summary``
    and ``sections`` counts. ``limits`` is the operator quota cap (``None`` =
    defaults, ``{}`` = off); payload ``meta.limits`` may only tighten it.
    """
    from isis_report_lib.api import _normalize_payload
    from isis_report_lib.exporting import collect_tables
    from isis_report_lib.formatting import DEFAULT_LOCALE
    from isis_report_lib.models import ReportPayload
    from isis_report_lib.service import prepare_report

    normalized = _normalize_payload(payload) if isinstance(payload, ReportPayload) else payload
    dataset, layout, meta = prepare_report(normalized, limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    sections = dataset.get("sections")
    return {
        "valid": True,
        "title": meta.get("title"),
        "locale": meta.get("locale") or DEFAULT_LOCALE,
        "tables": [
            {
                "key": table.key,
                "rows": len(table.rows),
                "columns": [column.key for column in table.columns],
            }
            for table in tables
        ],
        "summary": len(summaries),
        "sections": len(sections) if isinstance(sections, list) else 0,
    }


_ERROR_KINDS = {
    "PayloadError": "payload",
    "LayoutError": "layout",
    "QuotaExceededError": "quota",
    "FormattingError": "formatting",
    "TemplateError": "template",
    "ExportError": "export",
    "InputError": "input",
    "PdfOptionError": "pdf",
    "PdfError": "pdf",
    "SignatureError": "signature",
}


def _validation_error_entry(error: ReportError) -> dict[str, Any]:
    """JSON-safe validation error entry with optional field path."""
    entry: dict[str, Any] = {"kind": _ERROR_KINDS.get(type(error).__name__, "error")}
    field = getattr(error, "field", None)
    if field:
        entry["field"] = str(field)
    entry["message"] = str(error)
    return entry


def _template_validation(
    template_name: str,
    template_dir: str | Path | None,
    meta: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Lint a template and return its report block plus any error entries."""

    from isis_report_lib.rendering import lint_template

    try:
        lint = lint_template(template_name, template_dir, meta)
    except ReportError as error:
        template = {"name": template_name, "valid": False, "variables": [], "unknown_variables": []}
        entry: dict[str, Any] = {
            "kind": "template",
            "field": getattr(error, "field", None) or template_name,
            "message": str(error),
        }
        return template, [entry]
    valid = not lint.unknown_variables
    template = {
        "name": template_name,
        "valid": valid,
        "variables": list(lint.variables),
        "unknown_variables": list(lint.unknown_variables),
    }
    errors: list[dict[str, Any]] = []
    if not valid:
        errors.append(
            {
                "kind": "template",
                "field": "template.unknown_variables",
                "message": f"Template {template_name!r} uses unknown variables: {', '.join(lint.unknown_variables)}",
            }
        )
    return template, errors


def _operator_limits(limits: dict[str, int] | None) -> dict[str, int]:
    """Effective operator caps: defaults for None, merged over defaults for partial maps."""
    if limits is None:
        return dict(DEFAULT_LIMITS)
    normalized = _normalize_limits(limits)
    return {**DEFAULT_LIMITS, **normalized} if normalized else {}


def _payload_limits(raw_payload: Any) -> dict[str, int]:
    """Best-effort normalized payload meta.limits for reporting on failures."""
    meta = raw_payload.get("meta") if isinstance(raw_payload, dict) else None
    if not isinstance(meta, dict) or meta.get("limits") is None:
        return {}
    try:
        return _normalize_limits(meta["limits"])
    except PayloadError:
        return {}


def validate_project_summary(
    payload: Any,
    template_name: str = "tabular.jinja",
    template_dir: str | Path | None = None,
    limits: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Validate a payload and its template and return one consolidated report.

    The report contains ``valid``, the payload summary (``title``, ``locale``,
    ``tables``, ``summary``, ``sections``), effective ``limits``, a ``template``
    block (``name``, ``valid``, ``variables``, ``unknown_variables``) and
    ``errors`` (``kind``, optional ``field``, ``message``). Composed payloads
    auto-select ``sections.jinja`` when the default template is kept. Validation
    failures (including a broken payload or quota error) still return a report
    instead of raising; the template is still linted from raw metadata when
    possible. ``limits`` is the operator cap (``None`` = defaults, ``{}`` = off).
    """
    from isis_report_lib.api import _normalize_payload
    from isis_report_lib.exporting import collect_tables
    from isis_report_lib.formatting import DEFAULT_LOCALE
    from isis_report_lib.models import ReportPayload
    from isis_report_lib.service import prepare_report

    normalized: Any = _normalize_payload(payload) if isinstance(payload, ReportPayload) else payload
    source: Any = normalized if isinstance(normalized, dict) else payload
    raw_meta: dict[str, Any] = source["meta"] if isinstance(source, dict) and isinstance(source.get("meta"), dict) else {}
    has_sections = isinstance(source, dict) and "sections" in source
    if not isinstance(template_name, str) or not template_name.strip():
        template_name = "tabular.jinja"
    effective_template = "sections.jinja" if has_sections and template_name == "tabular.jinja" else template_name
    operator = _operator_limits(limits)
    effective_limits = _effective_limits(operator, _payload_limits(source))
    try:
        dataset, layout, meta = prepare_report(normalized, limits=limits)
        tables, summaries = collect_tables(dataset, layout, meta)
    except ReportError as error:
        template, template_errors = _template_validation(effective_template, template_dir, raw_meta)
        sections = source.get("sections") if isinstance(source, dict) else None
        title = raw_meta.get("title")
        locale = raw_meta.get("locale")
        return {
            "valid": False,
            "title": title if isinstance(title, str) else None,
            "locale": locale if isinstance(locale, str) else None,
            "tables": [],
            "summary": 0,
            "sections": len(sections) if isinstance(sections, list) else 0,
            "limits": effective_limits,
            "template": template,
            "errors": [_validation_error_entry(error), *template_errors],
        }
    template, errors = _template_validation(effective_template, template_dir, meta)
    sections = dataset.get("sections")
    return {
        "valid": not errors,
        "title": meta.get("title"),
        "locale": meta.get("locale") or DEFAULT_LOCALE,
        "tables": [
            {
                "key": table.key,
                "rows": len(table.rows),
                "columns": [column.key for column in table.columns],
            }
            for table in tables
        ],
        "summary": len(summaries),
        "sections": len(sections) if isinstance(sections, list) else 0,
        "limits": effective_limits,
        "template": template,
        "errors": errors,
    }


def _count_data_records(data: Any) -> int:
    """Count record objects in a data tree (every dict under lists counts, at any depth).

    Iterative (no recursion limit): a hostile payload nests arbitrarily deep.
    """
    count = 0
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, dict):
            count += 1
            stack.extend(node.values())
    return count


def _count_payload_records(payload: dict[str, Any]) -> int:
    """Records driving row rendering: tabular ``data`` or table/crosstab ``data`` + kpi ``items``.

    Sections are dicts here (the ReportPayload gate rejects anything else).
    """
    if "sections" in payload:
        sections = payload.get("sections", []) or []
        total = 0
        for section in sections:
            stype = section.get("type", "table")
            if stype in ("table", "crosstab"):
                total += _count_data_records(section.get("data", []))
            elif stype == "kpi":
                total += _count_data_records(section.get("items", []))
        return total
    return _count_data_records(payload.get("data", []))


class _SizeLimitReached(Exception):
    """Raised by :func:`_payload_size` once the measured size passes the limit."""

    def __init__(self, size: int) -> None:
        super().__init__(size)
        self.size = size


def _payload_size(payload: Any, limit: int) -> int:
    """Return the UTF-8 size of the JSON payload, stopping once ``limit`` is passed.

    Uses the same encoder settings as the previous whole-payload
    ``json.dumps`` check (``sort_keys``, ``default=str``) but consumes the
    encoder's chunks, so memory stays bounded and an oversized payload is
    rejected without serializing all of it.
    """
    total = 0
    for chunk in json.JSONEncoder(sort_keys=True, default=str).iterencode(payload):
        # ensure_ascii is on, so every chunk is ASCII: len() is the byte count.
        total += len(chunk)
        if total > limit:
            raise _SizeLimitReached(total)
    return total


def _check_payload_quotas(payload: dict[str, Any], limits: dict[str, int]) -> None:
    """Enforce the effective operator/payload quotas before any expensive shaping."""
    max_rows = limits.get("max_rows")
    max_bytes = limits.get("max_bytes")
    if max_rows is None and max_bytes is None:
        return
    if max_bytes is not None:
        try:
            size = _payload_size(payload, max_bytes)
        except _SizeLimitReached as over:
            raise QuotaExceededError(
                f"Payload is at least {over.size} bytes, exceeding the max_bytes limit ({max_bytes})",
                field="meta.limits.max_bytes",
            ) from None
        except RecursionError as e:
            raise QuotaExceededError("Payload is nested too deeply to measure its size", field="meta.limits.max_bytes") from e
        if size > max_bytes:
            raise QuotaExceededError(
                f"Payload is {size} bytes, exceeding the max_bytes limit ({max_bytes})",
                field="meta.limits.max_bytes",
            )
    if max_rows is not None:
        total = _count_payload_records(payload)
        if total > max_rows:
            raise QuotaExceededError(
                f"Payload has {total} data records, exceeding the max_rows limit ({max_rows})",
                field="meta.limits.max_rows",
            )


def _validate_payload_shape(payload: Any) -> None:
    """Validate the payload envelope against ReportPayload (fail closed).

    Deep layout/field rules stay incremental (layout.py, formatting.py); this
    gate ensures the top-level shape and meta keys are known before any work.
    """
    from pydantic import ValidationError

    from isis_report_lib.models import ReportPayload

    if not isinstance(payload, dict):
        raise PayloadError(f"Invalid payload (must be an object): {type(payload).__name__}", field="payload")
    try:
        ReportPayload.model_validate(payload)
    except ValidationError as e:
        errors = e.errors(include_url=False)
        details = "; ".join(f"{'.'.join(str(part) for part in err['loc']) or 'payload'}: {err['msg']}" for err in errors[:3])
        more = f" (+{e.error_count() - 3} more)" if e.error_count() > 3 else ""
        problems = "problem" if e.error_count() == 1 else "problems"
        first_field = ".".join(str(part) for part in errors[0]["loc"]) if errors else None
        raise PayloadError(
            f"Invalid payload ({e.error_count()} {problems}): {log_value(details, max_length=800)}{more}",
            field=first_field or None,
        ) from None
