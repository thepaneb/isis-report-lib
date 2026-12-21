"""Report generation pipeline: Fetch -> Process -> HTML -> PDF."""

import json
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, final

from isis_report_lib.errors import LayoutError, PayloadError, QuotaExceededError, ReportError
from isis_report_lib.logging_utils import get_logger, log_value

logger = get_logger()

_LIMIT_KEYS = ("max_rows", "max_bytes")

# Operator-level safety net. Payload ``meta.limits`` may only tighten these;
# set ``limits={}`` on the API (CLI ``--unlimited``) to opt out.
DEFAULT_LIMITS: dict[str, int] = {"max_rows": 1_000_000, "max_bytes": 64 * 1024 * 1024}


def with_meta_defaults(meta: dict[str, Any]) -> dict[str, Any]:
    """Fill display metadata the payload did not provide (e.g. print timestamp)."""
    meta = dict(meta)
    if not meta.get("printed_at"):
        meta["printed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    if not meta.get("direction"):
        meta["direction"] = "ltr"
    if meta.get("source_note") is not None and (not isinstance(meta["source_note"], str) or not meta["source_note"]):
        raise PayloadError("Invalid meta.source_note (must be a non-empty string)", field="meta.source_note")
    if meta.get("summary_side") is not None and meta["summary_side"] not in ("top", "bottom"):
        raise PayloadError("Invalid meta.summary_side (expected top|bottom)", field="meta.summary_side")
    if meta.get("logo") is not None:
        from isis_report_lib.media import normalize_image_src

        meta["logo"] = normalize_image_src(meta["logo"], "meta.logo")
    if meta.get("watermark") is not None:
        from isis_report_lib.media import normalize_watermark

        meta["watermark"] = normalize_watermark(meta["watermark"])
    if "limits" in meta and meta["limits"] is not None:
        meta["limits"] = _normalize_limits(meta["limits"])
    if meta.get("style") is not None:
        from isis_report_lib.formatting import normalize_part_styles

        meta["style"] = normalize_part_styles(meta["style"])
    if meta.get("theme") is not None:
        from isis_report_lib.themes import normalize_theme

        tokens = normalize_theme(meta["theme"])
        if tokens:
            meta["theme_tokens"] = tokens
    return meta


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


def _check_payload_quotas(payload: dict[str, Any], limits: dict[str, int]) -> None:
    """Enforce the effective operator/payload quotas before any expensive shaping."""
    max_rows = limits.get("max_rows")
    max_bytes = limits.get("max_bytes")
    if max_rows is None and max_bytes is None:
        return
    if max_bytes is not None:
        try:
            size = len(json.dumps(payload, sort_keys=True, default=str).encode("utf-8"))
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


def prepare_report(payload: dict[str, Any], limits: dict[str, int] | None = None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Build (dataset, layout, meta) from a normalized payload dict (shared by all outputs).

    ``limits`` is the operator cap: ``None`` applies :data:`DEFAULT_LIMITS`,
    ``{}`` disables the operator cap, and a dict sets explicit caps. Payload
    ``meta.limits`` may only tighten the effective values.
    """
    from isis_report_lib.footer import configure_footer
    from isis_report_lib.layout import (
        assign_report_footnotes,
        build_report,
        collect_footnotes,
        infer_layout,
        is_template_format,
        template_header_layout,
    )

    _validate_payload_shape(payload)
    meta = with_meta_defaults(payload.get("meta", {}) or {})
    operator_limits = _normalize_limits(DEFAULT_LIMITS if limits is None else limits)
    _check_payload_quotas(payload, _effective_limits(operator_limits, meta.get("limits")))
    if "sections" in payload:
        dataset, layout, _meta = _prepare_sections(payload.get("sections", []) or [], meta)
        configure_footer(meta, layout, dataset)
        assign_report_footnotes(layout, dataset.get("sections", []))
        for section in dataset.get("sections", []):
            stype = section.get("type", "table")
            if stype == "table":
                section["footnotes"] = collect_footnotes(section.get("layout", {}))
            elif stype == "crosstab":
                ct = section.get("crosstab")
                section["footnotes"] = _crosstab_footnotes(ct) if ct is not None else []
            elif stype == "kpi":
                section["footnotes"] = _item_footnotes(section.get("items", []))
        return dataset, layout, meta
    data = payload.get("data", [])
    layout_raw = payload.get("layout")
    try:
        if layout_raw:
            dataset, layout = build_report(data, layout_raw)
        elif is_template_format(data):
            layout = template_header_layout(data)
            dataset = {"groups": data, "summary": None}
        else:
            layout = infer_layout(data)
            dataset = {
                "groups": [{"fields": r} if isinstance(r, dict) else {"fields": {"value": r}} for r in data],
                "summary": None,
            }
    except RecursionError as e:
        raise LayoutError("Report layout is nested too deeply to build", field="layout") from e
    configure_footer(meta, layout, dataset, layout_raw)
    assign_report_footnotes(layout)
    layout["footnotes"] = collect_footnotes(layout)
    return dataset, layout, meta


def _crosstab_footnotes(ct: Any) -> list[tuple[str, str]]:
    """Collect (mark, text) from crosstab row/column/measure defs in order."""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for part in (getattr(ct, "row_field", {}), getattr(ct, "col_field", {}), getattr(ct, "measure_field", {})):
        note = part.get("footnote") if isinstance(part, dict) else None
        if isinstance(note, dict) and note.get("mark") and note.get("mark") not in seen:
            seen.add(note["mark"])
            found.append((note["mark"], note.get("text", "")))
    return found


def _item_footnotes(items: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Collect (mark, text) from KPI items in order."""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for item in items or []:
        note = item.get("footnote") if isinstance(item, dict) else None
        if isinstance(note, dict) and note.get("mark") and note.get("mark") not in seen:
            seen.add(note["mark"])
            found.append((note["mark"], note.get("text", "")))
    return found


def _section_source(section: dict[str, Any], index: int | None = None) -> str:
    """Validate and return a section's ``source`` note ("" when absent)."""
    source = section.get("source", "")
    if source is None or source == "":
        return ""
    if not isinstance(source, str):
        field = f"sections.{index}.source" if index is not None else "sections.source"
        raise PayloadError("Invalid section source (must be a string)", field=field)
    return source


def _prepare_sections(sections: list[dict[str, Any]], meta: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Build a composed document: table/text/kpi/chart/image/toc sections sharing the report meta."""
    from isis_report_lib.layout import build_report

    built: list[dict[str, Any]] = []
    for index, section in enumerate(sections):
        base = f"sections.{index}"
        if not isinstance(section, dict):
            raise PayloadError("Invalid section (must be an object)", field=base)
        stype = section.get("type", "table")
        if not isinstance(stype, str):
            raise PayloadError("Invalid section type (must be a string)", field=f"{base}.type")
        if stype in ("table", "crosstab"):
            data = section.get("data", [])
            if data is None:
                data = []
            if isinstance(data, dict) or not isinstance(data, (list, tuple)):
                raise PayloadError(f"Invalid {stype} section data (must be a list of records)", field=f"{base}.data")
        if stype == "table":
            layout_raw = section.get("layout", {})
            if layout_raw is None:
                layout_raw = {}
            if not isinstance(layout_raw, dict):
                raise PayloadError("Invalid table section layout (must be an object)", field=f"{base}.layout")
            dataset, layout = build_report(list(data), layout_raw)
            entry: dict[str, Any] = {"type": "table", "title": section.get("title"), "dataset": dataset, "layout": layout}
            if isinstance(section.get("empty_text"), str) and section["empty_text"]:
                entry["empty_text"] = section["empty_text"]
            built.append(entry)
        elif stype == "text":
            paragraphs = section.get("paragraphs", [section["body"]] if "body" in section else [])
            if not isinstance(paragraphs, list) or not all(isinstance(p, str) for p in paragraphs):
                raise PayloadError("Invalid text section (need paragraphs: [...])", field=f"{base}.paragraphs")
            built.append({"type": "text", "title": section.get("title"), "paragraphs": paragraphs})
        elif stype == "kpi":
            from isis_report_lib.formatting import normalize_footnote

            raw_items = section.get("items", [])
            if not isinstance(raw_items, list):
                raise PayloadError("Invalid kpi section (need items: [...])", field=f"{base}.items")
            items = []
            for item_index, raw in enumerate(raw_items, start=1):
                if not isinstance(raw, dict) or "label" not in raw:
                    raise PayloadError("Invalid kpi item (need at least a label)", field=f"{base}.items.{item_index - 1}")
                item = dict(raw)
                if "footnote" in item:
                    try:
                        item["footnote"] = normalize_footnote(item["footnote"], f"kpi item {item_index}")
                    except ValueError as error:
                        raise PayloadError(
                            str(error),
                            field=f"{base}.items.{item_index - 1}.footnote",
                        ) from None
                items.append(item)
            built.append({"type": "kpi", "title": section.get("title"), "items": items})
        elif stype == "chart":
            from isis_report_lib.charts import build_chart

            chart_spec = section.get("chart")
            if not isinstance(chart_spec, dict):
                chart_spec = {}
            try:
                svg = build_chart(chart_spec)
            except PayloadError as error:
                suffix = f".chart.{error.field}" if error.field else ".chart"
                raise PayloadError(str(error), field=f"{base}{suffix}") from None
            built.append(
                {
                    "type": "chart",
                    "title": section.get("title") or chart_spec.get("title"),
                    "svg": svg,
                    "chart": chart_spec,
                }
            )
        elif stype == "crosstab":
            from isis_report_lib.crosstab import build_crosstab

            try:
                ct = build_crosstab(section.get("data", []), section)
            except PayloadError as error:
                suffix = f".{error.field}" if error.field and error.field != "crosstab" else ""
                raise PayloadError(str(error), field=f"{base}{suffix}") from None
            built.append({"type": "crosstab", "title": section.get("title"), "crosstab": ct})
        elif stype == "image":
            from isis_report_lib.media import normalize_image_src

            try:
                src = normalize_image_src(section.get("src"), "image section src")
            except PayloadError as error:
                raise PayloadError(str(error), field=f"{base}.src") from None
            alt = section.get("alt", "")
            caption = section.get("caption", "")
            if alt is None:
                alt = ""
            if caption is None:
                caption = ""
            if not isinstance(alt, str):
                raise PayloadError("Invalid image section alt (must be a string)", field=f"{base}.alt")
            if not isinstance(caption, str):
                raise PayloadError("Invalid image section caption (must be a string)", field=f"{base}.caption")
            width = section.get("width")
            if width is not None and (isinstance(width, bool) or not isinstance(width, int) or not 16 <= width <= 1600):
                raise PayloadError("Invalid image section width (must be an integer 16..1600)", field=f"{base}.width")
            align = section.get("align", "center")
            if align not in ("left", "center", "right"):
                raise PayloadError("Invalid image section align (expected left|center|right)", field=f"{base}.align")
            built.append(
                {
                    "type": "image",
                    "title": section.get("title"),
                    "src": src,
                    "alt": alt,
                    "caption": caption,
                    "width": width,
                    "align": align,
                }
            )
        elif stype == "toc":
            built.append({"type": "toc", "title": section.get("title"), "items": []})
        elif stype == "html":
            content = section.get("html")
            if not isinstance(content, str) or not content.strip():
                raise PayloadError("Invalid html section (needs a non-empty 'html' string)", field=f"{base}.html")
            built.append({"type": "html", "title": section.get("title"), "html": content})
        else:
            from isis_report_lib.sections import available_sections, render_custom_section

            rendered = render_custom_section(stype, section)
            if rendered is None:
                custom = sorted(available_sections())
                extra = f" or a registered plugin ({', '.join(custom)})" if custom else ""
                raise PayloadError(
                    f"Unknown section type (expected table|text|kpi|chart|crosstab|image|toc|html{extra})",
                    field=f"{base}.type",
                )
            built.append({"type": "html", "title": section.get("title"), "html": rendered})
    anchors: list[dict[str, str]] = []
    anchor_index = 0
    for entry in built:
        if entry.get("title") and entry.get("type") != "toc":
            anchor_index += 1
            entry["anchor"] = f"section-{anchor_index}"
            anchors.append({"title": entry["title"], "anchor": entry["anchor"]})
    for entry in built:
        if entry.get("type") == "toc":
            entry["items"] = anchors
    for index, (entry, section) in enumerate(zip(built, sections, strict=True)):
        if not isinstance(section, dict):
            continue
        source = _section_source(section, index)
        if source:
            entry["source"] = source
    return {"sections": built}, {"groups": {"header": []}}, meta


class BaseReportService(ABC):
    """Defines the report lifecycle; ``execute`` enforces the step order."""

    @final
    async def execute(self, payload: dict[str, Any]) -> bytes:
        service_name = self.__class__.__name__
        try:
            logger.info("Starting report processing: %s", log_value(service_name))
            raw_data = await self._fetch_data(payload)
            processed_data = await self._process_data(raw_data, payload)
            html_content = await self._render_html(processed_data, payload)
            pdf_bytes = await self._generate_pdf(html_content)
            logger.info("Report %s generated successfully.", log_value(service_name))
            return pdf_bytes
        except Exception:
            logger.exception("Pipeline failed for service %s", log_value(service_name))
            raise

    @abstractmethod
    async def _fetch_data(self, payload: dict[str, Any]) -> Any:
        """Retrieve raw data from the payload."""

    @abstractmethod
    async def _process_data(self, data: Any, payload: dict[str, Any]) -> Any:
        """Apply layout conversion / data shaping."""

    @abstractmethod
    async def _render_html(self, data: Any, payload: dict[str, Any]) -> str:
        """Render the Jinja2 template."""

    @abstractmethod
    async def _generate_pdf(self, html: str) -> bytes:
        """Convert HTML to PDF."""


class TabularReportService(BaseReportService):
    """Default tabular implementation of the pipeline."""

    def __init__(
        self,
        pdf_options: dict[str, Any] | None = None,
        template_dir: str | Path | None = None,
        template_name: str = "tabular.jinja",
        allowed_hosts: list[str] | None = None,
        limits: dict[str, int] | None = None,
        debug_dir: str | Path | None = None,
    ) -> None:
        from isis_report_lib import pdf as _pdf
        from isis_report_lib.pdf import validate_allowed_hosts

        self._pdf_options = pdf_options or {}
        self._template_dir = template_dir
        self._template_name = template_name
        self._allowed_hosts = validate_allowed_hosts(allowed_hosts)
        self._limits = limits
        self._debug_dir = debug_dir
        self._printed_at: str | None = None
        self._meta_locale: str = "pt-BR"
        self._page: dict[str, Any] = {}
        self._meta: dict[str, Any] = {}
        self._footer_lines: list[str] = []
        self._pdf_module = _pdf

    async def _fetch_data(self, payload: dict[str, Any]) -> Any:
        return payload.get("data", [])

    async def _process_data(self, data: Any, payload: dict[str, Any]) -> dict[str, Any]:
        dataset, layout, meta = prepare_report({**payload, "data": data}, limits=self._limits)
        self._printed_at = meta.get("printed_at")
        self._meta_locale = meta.get("locale", "pt-BR")
        self._page = meta.get("page", {}) or {}
        footer = meta.get("footer")
        self._footer_lines = list(footer.get("lines", [])) if isinstance(footer, dict) else []
        self._meta = meta
        return {"dataset": dataset, "layout": layout, "meta": meta}

    async def _render_html(self, data: dict[str, Any], payload: dict[str, Any]) -> str:
        from isis_report_lib.rendering import arender_report_html

        template_name = self._template_name
        if "sections" in data.get("dataset", {}) and template_name == "tabular.jinja":
            template_name = "sections.jinja"
        return await arender_report_html(
            dataset=data["dataset"],
            layout=data["layout"],
            meta=data["meta"],
            template_name=template_name,
            template_dir=self._template_dir,
        )

    async def _generate_pdf(self, html: str) -> bytes:
        from isis_report_lib.pdf import default_footer
        from isis_report_lib.pdf_backends import resolve_backend

        options = dict(self._page_pdf_options())
        backend = resolve_backend(self._pdf_options)
        # Print timestamp goes in the repeated page footer (right side); an
        # explicit footer_template always wins. WeasyPrint has no Playwright
        # footer templates, so only set the Chromium default there. PDF/UA
        # disables the Chromium header/footer because it is untagged content.
        if backend != "weasyprint":
            metadata = self._pdf_metadata()
            if (
                options.get("pdf_ua")
                or options.get("pdf_ua2")
                or options.get("pdf_a")
                or options.get("encryption")
                or options.get("metadata") is not None
                or options.get("factur_x") is not None
            ) and metadata:
                existing = options.get("metadata")
                if existing is not None and not isinstance(existing, dict):
                    raise PayloadError("PDF metadata must be an object", field="pdf_options.metadata")
                options["metadata"] = {**metadata, **(existing or {})}
            if not options.get("pdf_ua") and not options.get("pdf_ua2"):
                if self._footer_lines and "footer_template" not in options:
                    self._expand_footer_margin(options, len(self._footer_lines) + 1)
                options.setdefault(
                    "footer_template",
                    default_footer(self._printed_at, locale=self._meta_locale, footer=self._footer_lines),
                )
        else:
            label = self._pdf_module.footer_labels(self._meta_locale)[0]
            left_lines = list(self._footer_lines)
            if self._printed_at:
                left_lines.append(f"{label} {self._printed_at}")
            if self._footer_lines and "weasyprint_footer_left" not in options:
                self._expand_footer_margin(options, len(left_lines))
            if left_lines:
                options.setdefault("weasyprint_footer_left", "\n".join(left_lines))
        return await self._pdf_module.get_pdf_from_html(html, allowed_hosts=self._allowed_hosts, debug_dir=self._debug_dir, **options)

    def _expand_footer_margin(self, options: dict[str, Any], line_count: int) -> None:
        """Grow the default bottom margin so the custom footer lines fit."""
        page_margins = self._page.get("margins") or {}
        if "margin" in self._pdf_options or (isinstance(page_margins, dict) and "bottom" in page_margins):
            return
        margin = options.get("margin")
        if isinstance(margin, dict):
            options["margin"] = {**margin, "bottom": f"{0.28 + 0.14 * line_count:.2f}in"}

    def _pdf_metadata(self) -> dict[str, str]:
        """Default PDF Info metadata derived from the report's ``meta``."""
        values = {
            "title": self._meta.get("title"),
            "author": self._meta.get("company"),
            "subject": self._meta.get("sub_title"),
            "language": self._meta.get("locale"),
            "creator": "isis-report-lib",
        }
        return {key: value for key, value in values.items() if isinstance(value, str) and value}

    def _page_pdf_options(self) -> dict[str, Any]:
        """Translate ``meta.page`` to ``page.pdf`` kwargs; explicit ``pdf_options`` win."""
        from isis_report_lib.pdf import DEFAULT_MARGIN

        page = self._page or {}
        options: dict[str, Any] = {"format": page.get("size", "A4")}
        if page.get("orientation") == "landscape":
            options["landscape"] = True
        elif page.get("orientation") not in (None, "portrait"):
            raise PayloadError("Invalid page orientation (expected portrait|landscape)", field="meta.page.orientation")
        margins = page.get("margins") or {}
        options["margin"] = {key: margins.get(key, DEFAULT_MARGIN[key]) for key in ("top", "bottom", "left", "right")}
        # PDF bookmarks from the document headings. Explicit pdf_options win,
        # so ``{"outline": False}`` opts out. Both backends support the outline.
        options.setdefault("outline", True)
        options.update(self._pdf_options)
        if "width" in options or "height" in options:
            # Explicit width/height define the page; ``format`` would conflict.
            options.pop("format", None)
        return options
