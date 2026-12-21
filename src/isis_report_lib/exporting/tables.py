"""Table collection from the shaped dataset/layout."""

from __future__ import annotations

from typing import Any

from isis_report_lib.formatting import localized_label
from isis_report_lib.models import Column, Table


def collect_tables(
    dataset: dict[str, Any], layout: dict[str, Any], meta: dict[str, Any] | None = None
) -> tuple[list[Table], list[tuple[str, Any, str]]]:
    """Flatten (dataset, layout) into tables plus (label, value, mask) summary rows."""
    return _collect(dataset, layout, meta, default_name="data")


def _collect(
    dataset: dict[str, Any], layout: dict[str, Any], meta: dict[str, Any] | None, default_name: str
) -> tuple[list[Table], list[tuple[str, Any, str]]]:
    summaries: list[tuple[str, Any, str]] = []
    by_key: dict[str, Table] = {}

    def table_for(key: str, columns: list[Column]) -> Table:
        if key not in by_key:
            by_key[key] = Table(key=key, columns=list(columns))
        return by_key[key]

    def visit(
        items: list[dict[str, Any]],
        frag: dict[str, Any],
        context: list[tuple[Column, Any]],
    ) -> None:
        header = frag.get("header", [])
        for item in items:
            if not isinstance(item, dict):
                continue
            fields = item.get("fields", {}) or {}
            ctx = list(context) + [
                (
                    Column(
                        key=f["name"],
                        label=f["label"],
                        mask=f.get("format_mask", "str"),
                        rules=list(f.get("cell_rules", []) or []),
                        field=f,
                    ),
                    fields.get(f["name"]),
                )
                for f in header
            ]
            details = item.get("details", {}) or {}
            layouts = frag.get("details", {}) or {}
            row_rules = frag.get("row_rules", {}) or {}
            for tkey, tlayout in layouts.items():
                table = details.get(tkey, {})
                rows = [r for r in table.get("rows", []) if isinstance(r, dict)]
                if not rows and not table.get("footer") and not table.get("empty_text"):
                    continue
                columns = _merge_columns([c for c, _ in ctx], tlayout)
                sheet = table_for(tkey, columns)
                if row_rules.get(tkey) and not sheet.row_rules:
                    sheet.row_rules = list(row_rules[tkey])
                if table.get("empty_text"):
                    sheet.note = table["empty_text"]
                _attach_notes(sheet, _notes_from_columns(columns))
                base = {c.key: v for c, v in ctx}
                for row in rows:
                    values = dict.fromkeys([c.key for c in columns])
                    values.update(base)
                    values.update(row)
                    sheet.rows.append(values)
                if table.get("footer"):
                    sheet.rows.append(dict(table["footer"]))
                    sheet.total_rows.add(len(sheet.rows) - 1)
            if item.get("groups") and frag.get("groups"):
                kids = [c for c in item["groups"] if isinstance(c, dict)]
                visit(kids, frag["groups"], ctx)
            footer = item.get("footer")
            if footer and frag.get("footer"):
                path = " / ".join(str(v) for _c, v in ctx if v not in (None, ""))
                for f in frag["footer"]:
                    value = footer.get(f["name"])
                    if value != "" and value is not None:
                        label = f"{path} / {f['label']}" if path else f["label"]
                        summaries.append((label, value, f.get("format_mask", "str")))

    top = dataset.get("groups", [])
    visit(top if isinstance(top, list) else [], layout.get("groups", {}), [])
    summary = dataset.get("summary") or {}
    for f in layout.get("summary", []) or []:
        if f["name"] in summary:
            summaries.append((f["label"], summary[f["name"]], f.get("format_mask", "str")))
    for section in dataset.get("sections", []) or []:
        if not isinstance(section, dict):
            continue
        stype = section.get("type", "table")
        if stype == "table":
            sub_tables, sub_summaries = _collect(
                section.get("dataset", {}), section.get("layout", {}), meta, section.get("title") or "table"
            )
            title = section.get("title")
            for table in sub_tables:
                key = table.key if not title or table.key == title else f"{title} - {table.key}"
                suffix, n = key, 2
                while suffix in by_key:
                    suffix, n = f"{key}_{n}", n + 1
                table.key = suffix
                _attach_notes(table, _section_notes(section))
                by_key[suffix] = table
            for label, value, mask in sub_summaries:
                summaries.append((f"{title} / {label}" if title else label, value, mask))
        elif stype == "text":
            paragraphs = [p for p in section.get("paragraphs", []) if isinstance(p, str)]
            if paragraphs:
                table = Table(
                    key=section.get("title") or "notes",
                    columns=[Column(key="text", label="Text")],
                    rows=[{"text": p} for p in paragraphs],
                )
                _attach_notes(table, _section_notes(section))
                by_key[section.get("title") or f"notes_{len(by_key)}"] = table
        elif stype == "html":
            from isis_report_lib.sanitize import html_to_text

            text = html_to_text(section.get("html", ""))
            if text:
                table = Table(
                    key=section.get("title") or "html",
                    columns=[Column(key="text", label="Text")],
                    rows=[{"text": line} for line in text.splitlines() if line.strip()],
                )
                _attach_notes(table, _section_notes(section))
                by_key[section.get("title") or f"html_{len(by_key)}"] = table
        elif stype == "kpi":
            rows = [{"label": i.get("label"), "value": i.get("value")} for i in section.get("items", []) if isinstance(i, dict)]
            if rows:
                table = Table(
                    key=section.get("title") or "kpi",
                    columns=[Column(key="label", label="Label"), Column(key="value", label="Value")],
                    rows=rows,
                )
                _attach_notes(table, _notes_from_field_dicts(section.get("items", [])))
                _attach_notes(table, _section_notes(section))
                by_key[section.get("title") or "kpi"] = table
        elif stype == "chart":
            spec = section.get("chart", {}) if isinstance(section.get("chart"), dict) else {}
            kind = spec.get("kind", "bar")
            numeric_scatter = kind == "scatter" and spec.get("x") is not None
            if numeric_scatter:
                from isis_report_lib.charts import scatter_xy

                xs, values = scatter_xy(spec)
                rows = [{"x": x, "value": value} for x, value in zip(xs, values, strict=True)]
                columns = [Column(key="x", label="X"), Column(key="value", label="Value")]
            elif kind == "bullet":
                labels = [str(label) for label in spec.get("labels", [])]
                rows = [
                    {"label": lb, "value": v, "target": target}
                    for lb, v, target in zip(labels, spec.get("values", []), spec.get("targets", []), strict=True)
                ]
                columns = [
                    Column(key="label", label="Label"),
                    Column(key="value", label="Value"),
                    Column(key="target", label=localized_label((meta or {}).get("locale"), "target")),
                ]
            elif kind in ("boxplot", "box"):
                from isis_report_lib.charts import box_plot_stats

                groups = box_plot_stats(spec.get("labels", []), spec.get("values", []))
                rows = [
                    {
                        "label": group["name"],
                        "low": group["low"],
                        "q1": group["q1"],
                        "median": group["median"],
                        "q3": group["q3"],
                        "high": group["high"],
                        "outliers": ", ".join(f"{value:g}" for value in group["outliers"]),
                    }
                    for group in groups
                ]
                columns = [
                    Column(key="label", label="Label"),
                    Column(key="low", label="Low"),
                    Column(key="q1", label="Q1"),
                    Column(key="median", label="Median"),
                    Column(key="q3", label="Q3"),
                    Column(key="high", label="High"),
                    Column(key="outliers", label="Outliers"),
                ]
            elif kind == "histogram":
                from isis_report_lib.charts import histogram_stats

                bins = histogram_stats(spec.get("values", []), spec.get("bins"))
                rows = [{"bin": f"{item['low']:g} - {item['high']:g}", "count": item["count"]} for item in bins]
                columns = [
                    Column(key="bin", label="Bin"),
                    Column(key="count", label="Count"),
                ]
            else:
                labels = [str(label) for label in spec.get("labels", [])]
                rows = [{"label": lb, "value": v} for lb, v in zip(labels, spec.get("values", []), strict=True)]
                columns = [Column(key="label", label="Label"), Column(key="value", label="Value")]
            if rows:
                key = section.get("title") or spec.get("title") or "chart"
                chart_info: dict[str, Any] = {
                    "kind": kind,
                    "title": key,
                    "color": spec.get("color"),
                    "orientation": spec.get("orientation"),
                    "x_title": spec.get("x_title"),
                    "y_title": spec.get("y_title"),
                    "width": spec.get("width"),
                    "height": spec.get("height"),
                    "style": spec.get("style"),
                    "legend": spec.get("legend"),
                }
                if numeric_scatter:
                    chart_info["numeric_x"] = True
                table = Table(key=key, columns=columns, rows=rows, chart=chart_info)
                _attach_notes(table, _section_notes(section))
                by_key[key] = table
        elif stype == "image":
            label = section.get("alt") or section.get("caption") or "image"
            key = section.get("title") or "image"
            suffix, n = key, 2
            while suffix in by_key:
                suffix, n = f"{key}_{n}", n + 1
            table = Table(key=suffix, columns=[Column(key="image", label="Image")], rows=[{"image": label}])
            _attach_notes(table, _section_notes(section))
            by_key[suffix] = table
        elif stype == "toc":
            rows = [{"section": item.get("title")} for item in section.get("items", []) if isinstance(item, dict) and item.get("title")]
            if rows:
                key = section.get("title") or "contents"
                suffix, n = key, 2
                while suffix in by_key:
                    suffix, n = f"{key}_{n}", n + 1
                table = Table(key=suffix, columns=[Column(key="section", label="Section")], rows=rows)
                _attach_notes(table, _section_notes(section))
                by_key[suffix] = table
        elif stype == "crosstab":
            from isis_report_lib.crosstab import build_crosstab, crosstab_table

            ct = section.get("crosstab")
            if ct is None:
                ct = build_crosstab(section.get("data", []), section)
            table = crosstab_table(ct, meta)
            if table.rows or table.note:
                title = section.get("title")
                key = title if title else table.key
                suffix, n = key, 2
                while suffix in by_key:
                    suffix, n = f"{key}_{n}", n + 1
                table.key = suffix
                _attach_notes(table, _notes_from_columns(table.columns))
                _attach_notes(table, _section_notes(section))
                by_key[suffix] = table
    if not by_key and top:
        header = layout.get("groups", {}).get("header", [])
        columns = [
            Column(
                key=f["name"],
                label=f["label"],
                mask=f.get("format_mask", "str"),
                rules=list(f.get("cell_rules", []) or []),
                field=f,
            )
            for f in header
        ]
        if columns:
            sheet = table_for(default_name, columns)
            _attach_notes(sheet, _notes_from_columns(columns))
            for item in top:
                if isinstance(item, dict):
                    fields = item.get("fields", {}) or {}
                    sheet.rows.append({c.key: fields.get(c.key) for c in columns})
    return list(by_key.values()), summaries


def _merge_columns(ctx_cols: list[Column], table_fields: list[dict[str, Any]]) -> list[Column]:
    """Context columns first, then table fields (no duplicates, order preserved)."""
    cols = list(ctx_cols)
    seen = {c.key for c in cols}
    for f in table_fields:
        if f["name"] not in seen:
            cols.append(
                Column(
                    key=f["name"],
                    label=f["label"],
                    mask=f.get("format_mask", "str"),
                    rules=list(f.get("cell_rules", []) or []),
                    field=f,
                )
            )
            seen.add(f["name"])
    return cols


def _column_mark(column: Column) -> str:
    """Footnote mark for a column ("" when the field has none)."""
    note = column.field.get("footnote") if isinstance(column.field, dict) else None
    if isinstance(note, dict) and note.get("mark"):
        return str(note["mark"])
    return ""


def _notes_from_columns(columns: list[Column]) -> list[tuple[str, str]]:
    """Ordered unique ``(mark, text)`` footnotes for a column list."""
    return _notes_from_field_dicts([c.field for c in columns])


def _notes_from_field_dicts(fields: list[Any]) -> list[tuple[str, str]]:
    """Ordered unique ``(mark, text)`` footnotes for normalized field/item dicts."""
    notes: list[tuple[str, str]] = []
    seen: set[str] = set()
    for f in fields or []:
        note = f.get("footnote") if isinstance(f, dict) else None
        if isinstance(note, dict) and note.get("mark") and note.get("mark") not in seen:
            seen.add(str(note["mark"]))
            notes.append((str(note["mark"]), str(note.get("text", ""))))
    return notes


def _section_notes(section: dict[str, Any]) -> list[tuple[str, str]]:
    """A section's ``source`` note as a ``("source", text)`` entry (or nothing)."""
    source = section.get("source", "")
    if isinstance(source, str) and source:
        return [("source", source)]
    return []


def _attach_notes(table: Table, notes: list[tuple[str, str]]) -> None:
    """Append note entries a table does not already reference."""
    known = {ref for ref, _text in table.notes}
    for ref, text in notes:
        if ref not in known:
            known.add(ref)
            table.notes.append((ref, text))
