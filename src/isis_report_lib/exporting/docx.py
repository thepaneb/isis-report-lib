"""Word (DOCX) export through the optional python-docx dependency."""

from __future__ import annotations

import base64
import io
import re
import zipfile
from functools import partial
from typing import Any, TypedDict

from isis_report_lib.exporting.values import _column_label, _document_properties, _guard_formula
from isis_report_lib.models import Table


class DocxOptions(TypedDict, total=False):
    """Options for the DOCX writer.

    ``reproducible`` rewrites the zip with fixed timestamps and document dates
    for byte-stable output.
    """

    reproducible: bool


_DOCX_OPTION_KEYS = {"reproducible"}


def _normalize_docx_options(options: dict[str, Any] | None) -> dict[str, Any]:
    from isis_report_lib.errors import ExportError

    if options is None:
        return {}
    if not isinstance(options, dict):
        raise ExportError("DOCX options must be an object", field="docx_options")
    unknown = set(options) - _DOCX_OPTION_KEYS
    if unknown:
        raise ExportError(f"Unsupported DOCX options: {', '.join(sorted(unknown))}", field=f"docx_options.{sorted(unknown)[0]}")
    for key in _DOCX_OPTION_KEYS:
        if key in options and not isinstance(options[key], bool):
            raise ExportError(f"DOCX {key} must be a boolean", field=f"docx_options.{key}")
    return dict(options)


def _make_reproducible(data: bytes) -> bytes:
    """Rewrite a DOCX zip with fixed entry timestamps and document dates."""
    fixed = (1980, 1, 1, 0, 0, 0)
    stamp = b"1970-01-01T00:00:00Z"
    source = zipfile.ZipFile(io.BytesIO(data))
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            content = source.read(info.filename)
            if info.filename == "docProps/core.xml":
                for tag in (b"created", b"modified"):
                    content = re.sub(
                        rb"(<dcterms:" + tag + rb"[^>]*>)[^<]*(</dcterms:" + tag + rb">)",
                        rb"\g<1>" + stamp + rb"\g<2>",
                        content,
                    )
            entry = zipfile.ZipInfo(info.filename, date_time=fixed)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = info.external_attr
            target.writestr(entry, content)
    source.close()
    return output.getvalue()


def _require_docx():
    """Import python-docx lazily so it stays an optional dependency."""
    try:
        import docx
    except ImportError as e:
        raise ImportError("DOCX export requires the 'docx' extra: pip install isis-report-lib[docx]") from e
    return docx


def _write_table(document: Any, table: Table, fmt: Any, *, include_source: bool = True) -> None:
    """Append one :class:`Table` (columns, rows, notes) to the document."""
    from isis_report_lib.exporting.csv import _cell_text

    if table.columns:
        sheet = document.add_table(rows=1, cols=len(table.columns))
        sheet.style = "Light Grid Accent 1"
        for index, column in enumerate(table.columns):
            sheet.rows[0].cells[index].text = _column_label(column)
        for position, record in enumerate(table.rows):
            cells = sheet.add_row().cells
            is_total = position in table.total_rows
            for index, column in enumerate(table.columns):
                text = _guard_formula(_cell_text(record, column, fmt), record.get(column.key))
                cells[index].text = str(text)
                if is_total:
                    for paragraph in cells[index].paragraphs:
                        for run in paragraph.runs:
                            run.bold = True
    if not table.rows and table.note:
        document.add_paragraph(str(table.note))
    for ref, text in table.notes:
        if not include_source and ref == "source":
            continue
        document.add_paragraph(f"[{ref}] {text}")


def _write_summary(document: Any, summaries: list[tuple[str, Any, str]], fmt: Any, locale: Any, level: int = 2) -> None:
    from isis_report_lib.formatting import localized_label

    if not summaries:
        return
    document.add_heading(localized_label(locale, "summary"), level=level)
    sheet = document.add_table(rows=1, cols=2)
    sheet.style = "Light Grid Accent 1"
    sheet.rows[0].cells[0].text = localized_label(locale, "item")
    sheet.rows[0].cells[1].text = localized_label(locale, "value")
    for label, value, mask in summaries:
        cells = sheet.add_row().cells
        cells[0].text = str(label)
        cells[1].text = str(fmt(value, mask))


def _add_image(
    document: Any,
    src: Any,
    *,
    width_px: int | None = None,
    width_inches: float | None = None,
    alt: str = "",
) -> None:
    """Embed a validated data-URI image (PNG/JPEG/GIF) into the document."""
    from isis_report_lib.media import normalize_image_src

    checked = normalize_image_src(src, "image")
    raw = base64.b64decode(checked.split(",", 1)[1], validate=True)
    kwargs: dict[str, Any] = {}
    if width_px is not None:
        from docx.shared import Inches

        kwargs["width"] = Inches(width_px / 96.0)
    elif width_inches is not None:
        from docx.shared import Inches

        kwargs["width"] = Inches(width_inches)
    shape = document.add_picture(io.BytesIO(raw), **kwargs)
    if alt and hasattr(shape, "_inline") and hasattr(shape._inline, "docPr"):
        shape._inline.docPr.set("descr", alt)


def _chart_spec_rows(spec: dict[str, Any], locale: str | None = None) -> tuple[list[str], list[list[Any]]]:
    kind = spec.get("kind", "bar")
    labels = [str(label) for label in spec.get("labels", [])]
    values = list(spec.get("values", [])) if isinstance(spec.get("values"), (list, tuple)) else []
    targets = list(spec.get("targets", [])) if isinstance(spec.get("targets"), (list, tuple)) else []
    if kind in ("boxplot", "box"):
        from isis_report_lib.charts import box_plot_stats

        groups = box_plot_stats(labels, spec.get("values", []))
        headers = ["Label", "Low", "Q1", "Median", "Q3", "High", "Outliers"]
        rows = [
            [
                group["name"],
                group["low"],
                group["q1"],
                group["median"],
                group["q3"],
                group["high"],
                ", ".join(f"{value:g}" for value in group["outliers"]),
            ]
            for group in groups
        ]
        return headers, rows
    if kind == "histogram":
        from isis_report_lib.charts import histogram_stats

        bins = histogram_stats(spec.get("values", []), spec.get("bins"))
        headers = ["Bin", "Count"]
        rows = [[f"{item['low']:g} - {item['high']:g}", item["count"]] for item in bins]
        return headers, rows
    rows = [[label, value] for label, value in zip(labels, values, strict=False)]
    if kind == "bullet" and targets:
        from isis_report_lib.formatting import localized_label

        for row, target in zip(rows, targets, strict=False):
            row.append(target)
        return ["Label", "Value", localized_label(locale, "target")], rows
    return ["Label", "Value"], rows


def _write_section(document: Any, section: dict[str, Any], meta: dict[str, Any], fmt: Any, locale: Any) -> None:
    """Render one built composed-document section in order."""
    title = section.get("title")
    if title:
        document.add_heading(str(title), level=2)
    stype = section.get("type", "table")
    if stype == "table":
        from isis_report_lib.exporting.tables import collect_tables

        tables, summaries = collect_tables(section.get("dataset", {}), section.get("layout", {}), meta)
        for table in tables:
            if table.key and str(table.key) != str(title or ""):
                document.add_heading(str(table.key), level=3)
            _write_table(document, table, fmt, include_source=False)
        _write_summary(document, summaries, fmt, locale, level=3)
    elif stype == "text":
        for paragraph in section.get("paragraphs", []) or []:
            if isinstance(paragraph, str):
                document.add_paragraph(paragraph)
    elif stype == "kpi":
        from isis_report_lib.formatting import localized_label

        items = [item for item in section.get("items", []) if isinstance(item, dict)]
        if items:
            sheet = document.add_table(rows=1, cols=2)
            sheet.style = "Light Grid Accent 1"
            sheet.rows[0].cells[0].text = localized_label(locale, "item")
            sheet.rows[0].cells[1].text = localized_label(locale, "value")
            for item in items:
                cells = sheet.add_row().cells
                cells[0].text = str(item.get("label", ""))
                cells[1].text = str(fmt(item.get("value"), item.get("format_mask", "str"), field=item))
        for mark, text in section.get("footnotes", []) or []:
            document.add_paragraph(f"[{mark}] {text}")
    elif stype == "crosstab":
        from isis_report_lib.crosstab import crosstab_table

        crosstab = section.get("crosstab")
        if crosstab is not None:
            table = crosstab_table(crosstab, meta)
            _write_table(document, table, fmt, include_source=False)
        for mark, text in section.get("footnotes", []) or []:
            document.add_paragraph(f"[{mark}] {text}")
    elif stype == "chart":
        raw_spec = section.get("chart")
        spec: dict[str, Any] = raw_spec if isinstance(raw_spec, dict) else {}
        headers, rows = _chart_spec_rows(spec, locale)
        if rows:
            sheet = document.add_table(rows=1, cols=len(headers))
            sheet.style = "Light Grid Accent 1"
            for index, header in enumerate(headers):
                sheet.rows[0].cells[index].text = header
            for row in rows:
                cells = sheet.add_row().cells
                for index, value in enumerate(row):
                    if index < len(cells):
                        cells[index].text = "" if value is None else str(value)
    elif stype == "image":
        _add_image(
            document,
            section.get("src"),
            width_px=section.get("width"),
            alt=str(section.get("alt") or ""),
        )
        caption = section.get("caption")
        if caption:
            document.add_paragraph(str(caption), style="Caption")
    elif stype == "toc":
        for item in section.get("items", []) or []:
            if isinstance(item, dict) and item.get("title"):
                document.add_paragraph(str(item["title"]), style="List Bullet")
    elif stype == "html":
        from isis_report_lib.sanitize import html_to_text

        text = html_to_text(section.get("html", ""))
        for line in text.splitlines():
            if line.strip():
                document.add_paragraph(line)
    source = section.get("source")
    if isinstance(source, str) and source:
        document.add_paragraph(f"[source] {source}")


def write_docx(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any] | None = None,
    stream: Any = None,
    sections: list[dict[str, Any]] | None = None,
    docx_options: dict[str, Any] | None = None,
) -> None:
    """Write tables + summary (or composed ``sections``) as a Word document to ``stream``.

    ``docx_options={"reproducible": True}`` rewrites the zip with fixed entry
    timestamps and core dates for byte-stable output.
    """
    if stream is None:
        raise ValueError("write_docx requires a binary stream")
    options = _normalize_docx_options(docx_options)
    docx = _require_docx()
    from isis_report_lib.formatting import format_value

    meta = meta or {}
    locale = meta.get("locale")
    fmt = partial(format_value, locale=locale or "pt-BR", currency=meta.get("currency"))
    document = docx.Document()
    properties = _document_properties(meta)
    if properties:
        core = document.core_properties
        if "title" in properties:
            core.title = properties["title"]
        if "subject" in properties:
            core.subject = properties["subject"]
        if "author" in properties:
            core.author = properties["author"]
        if "description" in properties:
            core.comments = properties["description"]
        if "language" in properties:
            core.language = properties["language"]
    if meta.get("title"):
        document.add_heading(str(meta["title"]), level=0)
    if meta.get("sub_title"):
        document.add_paragraph(str(meta["sub_title"]))
    if meta.get("logo"):
        _add_image(document, meta["logo"], width_inches=1.5, alt=str(meta.get("company") or "Logo"))
    if meta.get("source_note"):
        document.add_paragraph(f"[source] {meta['source_note']}")
    if sections:
        for section in sections:
            if isinstance(section, dict):
                _write_section(document, section, meta, fmt, locale)
    else:
        for table in tables:
            document.add_heading(str(table.key), level=2)
            _write_table(document, table, fmt)
        _write_summary(document, summaries, fmt, locale)
    if options.get("reproducible"):
        buffer = io.BytesIO()
        document.save(buffer)
        stream.write(_make_reproducible(buffer.getvalue()))
    else:
        document.save(stream)
