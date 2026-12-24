"""Report generation pipeline: Fetch -> Process -> HTML -> PDF."""

from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, final

from isis_report_lib.errors import LayoutError, PayloadError
from isis_report_lib.logging_utils import get_logger, log_value
from isis_report_lib.validation import (  # noqa: F401
    DEFAULT_LIMITS,
    _check_payload_quotas,
    _count_data_records,
    _count_payload_records,
    _effective_limits,
    _normalize_limits,
    _operator_limits,
    _payload_limits,
    _template_validation,
    _validation_error_entry,
    check_quotas,
    normalize_limits,
    validate_payload,
    validate_payload_summary,
    validate_project_summary,
)

logger = get_logger()


def with_meta_defaults(meta: dict[str, Any]) -> dict[str, Any]:
    """Fill display metadata the payload did not provide (e.g. print timestamp)."""
    out = meta
    if not out.get("printed_at") or not out.get("direction"):
        out = dict(out)
        if not out.get("printed_at"):
            out["printed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        if not out.get("direction"):
            out["direction"] = "ltr"
    if out.get("source_note") is not None and (not isinstance(out["source_note"], str) or not out["source_note"]):
        raise PayloadError("Invalid meta.source_note (must be a non-empty string)", field="meta.source_note")
    if out.get("summary_side") is not None and out["summary_side"] not in ("top", "bottom"):
        raise PayloadError("Invalid meta.summary_side (expected top|bottom)", field="meta.summary_side")
    if out.get("logo") is not None:
        from isis_report_lib.media import normalize_image_src

        logo = normalize_image_src(out["logo"], "meta.logo")
        if logo is not out.get("logo"):
            if out is meta:
                out = dict(out)
            out["logo"] = logo
    if out.get("watermark") is not None:
        from isis_report_lib.media import normalize_watermark

        watermark = normalize_watermark(out["watermark"])
        if watermark is not out.get("watermark"):
            if out is meta:
                out = dict(out)
            out["watermark"] = watermark
    if "limits" in out and out["limits"] is not None:
        limits = _normalize_limits(out["limits"])
        if limits is not out.get("limits"):
            if out is meta:
                out = dict(out)
            out["limits"] = limits
    if out.get("style") is not None:
        from isis_report_lib.formatting import normalize_part_styles

        style = normalize_part_styles(out["style"])
        if style is not out.get("style"):
            if out is meta:
                out = dict(out)
            out["style"] = style
    if out.get("theme") is not None:
        from isis_report_lib.themes import normalize_theme

        tokens = normalize_theme(out["theme"])
        if tokens and tokens != out.get("theme_tokens"):
            if out is meta:
                out = dict(out)
            out["theme_tokens"] = tokens
    return out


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
            dataset, layout = build_report(data, layout_raw)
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
