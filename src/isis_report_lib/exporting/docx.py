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


def _hex_value(color: Any) -> str | None:
    if not isinstance(color, str):
        return None
    value = color.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    if len(value) != 6:
        return None
    try:
        int(value, 16)
    except ValueError:
        return None
    return value.upper()


def _apply_run_style(run: Any, spec: dict[str, Any]) -> None:
    if not spec:
        return
    from docx.shared import RGBColor

    color = _hex_value(spec.get("color"))
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    if "bold" in spec:
        run.bold = bool(spec["bold"])
    if "italic" in spec:
        run.italic = bool(spec["italic"])


def _shade_paragraph(paragraph: Any, fill: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    value = _hex_value(fill)
    if value is None:
        return
    pPr = paragraph._p.get_or_add_pPr()
    shd = pPr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        pPr.append(shd)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), value)


def _apply_paragraph_style(paragraph: Any, spec: dict[str, Any] | None) -> None:
    if not spec:
        return
    for run in paragraph.runs:
        _apply_run_style(run, spec)
    if spec.get("background"):
        _shade_paragraph(paragraph, spec["background"])


def _shade_cell(cell: Any, fill: Any) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    value = _hex_value(fill)
    if value is None:
        return
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcPr.append(shd)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), value)


def _style_cell(cell: Any, spec: dict[str, Any]) -> None:
    if not spec:
        return
    for paragraph in cell.paragraphs:
        for run in paragraph.runs:
            _apply_run_style(run, spec)
    if spec.get("background"):
        _shade_cell(cell, spec["background"])


def _mark_header_row(row: Any) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        marker = OxmlElement("w:tblHeader")
        marker.set(qn("w:val"), "true")
        trPr.append(marker)


def _style_header_row(row: Any, palette: dict[str, Any]) -> None:
    _mark_header_row(row)
    header = palette.get("header") or {}
    for cell in row.cells:
        _shade_cell(cell, header.get("background"))
        _style_cell(cell, header)


def _usable_width(document: Any) -> int:
    from docx.shared import Inches

    section = document.sections[-1]
    page_width = getattr(section, "page_width", None)
    left = getattr(section, "left_margin", None)
    right = getattr(section, "right_margin", None)
    if page_width is not None and left is not None and right is not None:
        usable = int(page_width - left - right)
        if usable > 0:
            return usable
    return int(Inches(6.5))


def _parse_docx_width(spec: Any, usable: int) -> int | None:
    if not isinstance(spec, str):
        return None
    text = spec.strip()
    try:
        if text.endswith("%"):
            return int(usable * float(text[:-1]) / 100)
        if text.endswith("ch"):
            from docx.shared import Inches

            return int(Inches(float(text[:-2]) / 10.0))
        if text.endswith("px"):
            from docx.shared import Inches

            return int(Inches(float(text[:-2]) / 96.0))
        if text.endswith("pt"):
            from docx.shared import Pt

            return int(Pt(float(text[:-2])))
        if text.endswith("in"):
            from docx.shared import Inches

            return int(Inches(float(text[:-2])))
        if text.endswith("cm"):
            from docx.shared import Cm

            return int(Cm(float(text[:-2])))
        if text.endswith("mm"):
            from docx.shared import Mm

            return int(Mm(float(text[:-2])))
    except ValueError:
        return None
    return None


def _apply_column_widths(document: Any, table: Any, columns: list[Any]) -> None:
    if not columns or len(table.columns) != len(columns):
        return
    from docx.shared import Emu, Inches

    specs = [((column.field or {}).get("width") if isinstance(column.field, dict) else None) for column in columns]
    if not any(specs):
        return
    usable = _usable_width(document)
    widths = [_parse_docx_width(spec, usable) for spec in specs]
    if not any(width is not None for width in widths):
        return
    explicit_total = sum(width for width in widths if width is not None)
    missing = [index for index, width in enumerate(widths) if width is None]
    if missing:
        remaining = max(usable - explicit_total, 0)
        share = remaining // len(missing) if remaining > 0 else int(Inches(0.5))
        for index in missing:
            widths[index] = share
    elif explicit_total > usable:
        scale = usable / explicit_total
        widths = [int(width * scale) if width is not None else 0 for width in widths]
    table.autofit = False
    for column, width in zip(table.columns, widths, strict=True):
        column.width = Emu(int(width or int(Inches(0.5))))
    for row in table.rows:
        for index, width in enumerate(widths):
            if index < len(row.cells):
                row.cells[index].width = Emu(int(width or int(Inches(0.5))))


def _docx_palette(meta: dict[str, Any]) -> dict[str, Any]:
    styles = meta.get("style") or {}
    if not isinstance(styles, dict):
        styles = {}
    theme_tokens = meta.get("theme_tokens") or {}
    if not isinstance(theme_tokens, dict):
        theme_tokens = {}
    brand_color = meta.get("accent_color") or theme_tokens.get("brand_color")
    header_spec = dict(styles.get("header") or {})
    header = {
        "color": header_spec.get("color", "#ffffff"),
        "background": header_spec.get("background") or brand_color or "#0a2f46",
        "bold": header_spec.get("bold", True),
        "italic": header_spec.get("italic", False),
    }
    title = dict(styles.get("title") or {})
    if "color" not in title and brand_color:
        title["color"] = brand_color
    subtitle = dict(styles.get("subtitle") or {})
    if "color" not in subtitle and brand_color:
        subtitle["color"] = brand_color
    section_heading = {"color": title.get("color") or brand_color} if (title.get("color") or brand_color) else {}
    return {
        "header": header,
        "title": title,
        "subtitle": subtitle,
        "summary": dict(styles.get("summary") or {}),
        "section_heading": section_heading,
    }


def _write_table(
    document: Any,
    table: Table,
    fmt: Any,
    palette: dict[str, Any],
    *,
    include_source: bool = True,
) -> None:
    """Append one :class:`Table` (columns, rows, notes) to the document."""
    from isis_report_lib.exporting.csv import _cell_text

    if table.columns:
        sheet = document.add_table(rows=1, cols=len(table.columns))
        sheet.style = "Light Grid Accent 1"
        for index, column in enumerate(table.columns):
            sheet.rows[0].cells[index].text = _column_label(column)
        _style_header_row(sheet.rows[0], palette)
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
        _apply_column_widths(document, sheet, table.columns)
    if not table.rows and table.note:
        document.add_paragraph(str(table.note))
    for ref, text in table.notes:
        if not include_source and ref == "source":
            continue
        document.add_paragraph(f"[{ref}] {text}")


def _write_summary(
    document: Any,
    summaries: list[tuple[str, Any, str]],
    fmt: Any,
    locale: Any,
    palette: dict[str, Any],
    level: int = 2,
) -> None:
    from isis_report_lib.formatting import localized_label

    if not summaries:
        return
    heading = document.add_heading(localized_label(locale, "summary"), level=level)
    summary_spec = palette.get("summary") or {}
    _apply_paragraph_style(heading, summary_spec or palette.get("section_heading"))
    sheet = document.add_table(rows=1, cols=2)
    sheet.style = "Light Grid Accent 1"
    sheet.rows[0].cells[0].text = localized_label(locale, "item")
    sheet.rows[0].cells[1].text = localized_label(locale, "value")
    _style_header_row(sheet.rows[0], palette)
    for label, value, mask in summaries:
        cells = sheet.add_row().cells
        cells[0].text = str(label)
        cells[1].text = str(fmt(value, mask))
        if summary_spec:
            for cell in cells:
                _style_cell(cell, summary_spec)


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


def _apply_footer(document: Any, meta: dict[str, Any]) -> None:
    """Render resolved meta.footer lines in every Word section footer."""
    footer = meta.get("footer")
    if not isinstance(footer, dict):
        return
    lines = footer.get("lines")
    if not isinstance(lines, list):
        text = footer.get("text")
        lines = text.splitlines() if isinstance(text, str) and text else []
    lines = [str(line) for line in lines]
    if not lines:
        return
    for section in document.sections:
        footer_part = section.footer
        footer_part.is_linked_to_previous = False
        paragraphs = footer_part.paragraphs
        for index, line in enumerate(lines):
            paragraph = paragraphs[index] if index < len(paragraphs) else footer_part.add_paragraph()
            paragraph.text = line
        for paragraph in paragraphs[len(lines) :]:
            paragraph.text = ""


def _write_section(
    document: Any,
    section: dict[str, Any],
    meta: dict[str, Any],
    fmt: Any,
    locale: Any,
    palette: dict[str, Any],
) -> None:
    """Render one built composed-document section in order."""
    heading_spec = palette.get("section_heading") or {}
    title = section.get("title")
    if title:
        _apply_paragraph_style(document.add_heading(str(title), level=2), heading_spec)
    stype = section.get("type", "table")
    if stype == "table":
        from isis_report_lib.exporting.tables import collect_tables

        tables, summaries = collect_tables(section.get("dataset", {}), section.get("layout", {}), meta)
        for table in tables:
            if table.key and str(table.key) != str(title or ""):
                _apply_paragraph_style(document.add_heading(str(table.key), level=3), heading_spec)
            _write_table(document, table, fmt, palette, include_source=False)
        _write_summary(document, summaries, fmt, locale, palette, level=3)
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
            _style_header_row(sheet.rows[0], palette)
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
            _write_table(document, table, fmt, palette, include_source=False)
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
            _style_header_row(sheet.rows[0], palette)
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
    palette = _docx_palette(meta)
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
        _apply_paragraph_style(document.add_heading(str(meta["title"]), level=0), palette["title"])
    if meta.get("sub_title"):
        _apply_paragraph_style(document.add_paragraph(str(meta["sub_title"])), palette["subtitle"])
    if meta.get("logo"):
        _add_image(document, meta["logo"], width_inches=1.5, alt=str(meta.get("company") or "Logo"))
    if meta.get("source_note"):
        document.add_paragraph(f"[source] {meta['source_note']}")
    if sections:
        for section in sections:
            if isinstance(section, dict):
                _write_section(document, section, meta, fmt, locale, palette)
    else:
        heading_spec = palette.get("section_heading") or {}
        for table in tables:
            _apply_paragraph_style(document.add_heading(str(table.key), level=2), heading_spec)
            _write_table(document, table, fmt, palette)
        _write_summary(document, summaries, fmt, locale, palette)
    _apply_footer(document, meta)
    if options.get("reproducible"):
        buffer = io.BytesIO()
        document.save(buffer)
        stream.write(_make_reproducible(buffer.getvalue()))
    else:
        document.save(stream)
