"""The build_report pipeline: aggregates, running balance and layout building."""

from decimal import Decimal, InvalidOperation
from statistics import median
from typing import Any

from isis_report_lib.errors import LayoutError
from isis_report_lib.layout.convert import _child_records, _is_group_node, split_layout_node
from isis_report_lib.layout.fields import (
    AGGREGATIONS,
    _apply_color_domains,
    _apply_spanner_spans,
    _visible_fields,
    format_field,
    validate_image_fields,
)
from isis_report_lib.layout.rows import filter_rows, sort_rows


def aggregate_values(rows: list[dict[str, Any]], field: str, func: str, decimal_mode: bool = False) -> Any:
    """Aggregate a field over sibling rows. Returns ``""`` when there is nothing to show.

    ``decimal_mode=True`` makes ``sum``/``avg`` accumulate with
    :class:`decimal.Decimal` (from ``str(value)``), so monetary totals do not
    drift by a cent.
    """
    if func not in AGGREGATIONS:
        raise ValueError(f"Unknown aggregate: {func!r} (expected one of {AGGREGATIONS})")
    if func == "count":
        return sum(1 for r in rows if isinstance(r, dict))
    if func == "distinct":
        seen: set[Any] = set()
        for row in rows:
            if not isinstance(row, dict) or field not in row or row[field] is None:
                continue
            try:
                seen.add(row[field])
            except TypeError:
                seen.add(str(row[field]))
        return len(seen)
    if decimal_mode and func in ("sum", "avg"):
        decimals: list[Decimal] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                decimals.append(Decimal(str(row[field])))
            except (KeyError, TypeError, ValueError, InvalidOperation):
                continue
        if not decimals:
            return ""
        total = sum(decimals, Decimal(0))
        return total if func == "sum" else total / len(decimals)
    numbers: list[float] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            numbers.append(float(row[field]))
        except (KeyError, TypeError, ValueError):
            continue
    if not numbers:
        return ""
    if func == "sum":
        return sum(numbers)
    if func == "avg":
        return sum(numbers) / len(numbers)
    if func == "median":
        return median(numbers)
    if func == "min":
        return min(numbers)
    return max(numbers)


def build_report(data_raw: list[dict[str, Any]], layout_raw: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build (dataset, layout) with parameters applied (filtering, sorting, totals).

    Layout shape mirrors ``convert_layout`` with ``footer`` lists added wherever
    aggregates are declared, plus top-level ``summary`` when declared there.

    Every top-level record must be an object: a declared layout maps fields by
    name, so a scalar row cannot be rendered faithfully — fail closed instead of
    guessing (STANDARDS §2.3).
    """
    for index, record in enumerate(data_raw):
        if not isinstance(record, dict):
            raise LayoutError(f"Invalid data record at index {index} (must be an object)", field=f"data.{index}")
    rows = sort_rows(filter_rows(data_raw, layout_raw.get("$print_when")), layout_raw.get("$order_by"))
    items = [_convert_item(record, layout_raw) for record in rows]
    inner = _build_layout(layout_raw, rows)
    collected, summary_defs = _collect_summary(rows, layout_raw)
    summary: dict[str, Any] | None = collected or None
    layout: dict[str, Any] = {"groups": inner}
    if summary_defs:
        layout["summary"] = [format_field(f, summary_defs[f]) for f in summary_defs]
    return {"groups": items, "summary": summary}, layout


def _collect_summary(rows: list[dict[str, Any]], node: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Grand totals: aggregates declared at any level, computed over all rows at that path."""
    field_defs, group_nodes, _options = split_layout_node(node)
    summary: dict[str, Any] = {}
    defs: dict[str, Any] = {}
    for f, d in field_defs.items():
        if d.get("aggregate"):
            value = aggregate_values(rows, f, d["aggregate"], bool(d.get("decimal")))
            if value != "" and value is not None:
                summary[f] = value
                defs[f] = d
    for gkey, sub in group_nodes.items():
        kids: list[dict[str, Any]] = []
        for r in rows:
            kids.extend(_child_records(r, gkey))
        sub_summary, sub_defs = _collect_summary(kids, sub)
        for f, v in sub_summary.items():
            if f not in summary:
                summary[f] = v
                defs[f] = sub_defs[f]
    return summary, defs


def _meaningful(values: dict[str, Any]) -> dict[str, Any] | None:
    """Return the dict only if at least one computed value is displayable."""
    if values and any(v != "" and v is not None for v in values.values()):
        return values
    return None


def template_header_layout(data: list[dict[str, Any]]) -> dict[str, Any]:
    """Header-only layout for data already in template format (records with ``fields``)."""
    sample = data[0].get("fields", {}) if data and isinstance(data[0], dict) else {}
    if not isinstance(sample, dict):
        sample = {}
    return {"groups": {"header": [format_field(k, {}) for k in sample]}}


def _has_nested_groups(sub_node: dict[str, Any]) -> bool:
    """True when the sub-layout declares a deeper group level (vs. a flat row list)."""
    return any(_is_group_node(v) for k, v in sub_node.items() if not k.startswith("$"))


def _convert_item(record: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    """Convert one raw record (recursive): fields, groups, detail tables + footers.

    A group key whose sub-layout declares deeper groups becomes nested ``groups``
    entries; a group key over a flat row list becomes a ``details`` table.
    Multiple tables per item are supported (e.g. products + fees).
    """
    field_defs, group_nodes, _options = split_layout_node(node)
    fields = {k: record.get(k) for k in field_defs if k in record}
    validate_image_fields(field_defs, [record])

    groups: list[dict[str, Any]] = []
    details: dict[str, Any] = {}
    footer_funcs: dict[str, tuple[str, bool]] = {}
    footer_rows: dict[str, list[dict[str, Any]]] = {}
    for key, sub_node in group_nodes.items():
        children = _child_records(record, key)
        children = sort_rows(filter_rows(children, sub_node.get("$print_when")), sub_node.get("$order_by"))
        sub_fields, _sub_groups, _sub_options = split_layout_node(sub_node)
        children = _apply_running_balance(children, sub_fields)
        if _has_nested_groups(sub_node):
            for f, d in sub_fields.items():
                if d.get("aggregate") and f not in footer_funcs:
                    footer_funcs[f] = (d["aggregate"], bool(d.get("decimal")))
                    footer_rows[f] = children
            for child in children:
                groups.append(_convert_item(child, sub_node))
        else:
            table: dict[str, Any] = {"rows": children}
            table_footer = _meaningful(
                {
                    f: aggregate_values(children, f, d["aggregate"], bool(d.get("decimal")))
                    for f, d in sub_fields.items()
                    if d.get("aggregate")
                }
            )
            if table_footer is not None:
                table["footer"] = table_footer
            empty_text = sub_node.get("empty_text")
            if isinstance(empty_text, str) and empty_text:
                table["empty_text"] = empty_text
            if children or "empty_text" in table:
                details[key] = table

    item: dict[str, Any] = {"fields": fields}
    if groups:
        item["groups"] = groups
    if details:
        item["details"] = details
    computed_footer = _meaningful(
        {f: aggregate_values(footer_rows[f], f, func, decimal_mode) for f, (func, decimal_mode) in footer_funcs.items()}
    )
    if computed_footer is not None:
        item["footer"] = computed_footer
    return item


def _apply_running_balance(rows: list[dict[str, Any]], field_defs: dict[str, Any]) -> list[dict[str, Any]]:
    """Fill ``running_balance`` columns with the cumulative sum of their source field.

    Spec form: ``"running_balance": "<source field>"`` (starts at zero) or
    ``"running_balance": {"of": "<source field>", "start": <opening balance>}``.
    ``"decimal": true`` on the field accumulates with ``Decimal`` instead of
    floats. Rows are copied so user-supplied dicts are never mutated. Non-numeric
    source values count as zero.
    """
    specs: dict[str, tuple[str, Any, bool]] = {}
    for key, value in field_defs.items():
        spec = value.get("running_balance") if isinstance(value, dict) else None
        decimal_mode = bool(value.get("decimal")) if isinstance(value, dict) else False
        if isinstance(spec, str):
            specs[key] = (spec, 0, decimal_mode)
        elif isinstance(spec, dict) and spec.get("of"):
            start = spec.get("start", 0) or 0
            try:
                float(start)
            except (TypeError, ValueError) as e:
                raise LayoutError(
                    f"Invalid running_balance start for {key!r}: {spec!r}",
                    field=f"layout.{key}.running_balance",
                ) from e
            specs[key] = (spec["of"], start, decimal_mode)
        elif spec is not None:
            raise LayoutError(
                f"Invalid running_balance spec for {key!r}: {spec!r}",
                field=f"layout.{key}.running_balance",
            )
    if not specs or not rows:
        return rows
    from decimal import Decimal, InvalidOperation

    out: list[dict[str, Any]] = []
    balances: dict[str, Any] = {}
    for row in rows:
        row = dict(row) if isinstance(row, dict) else row
        out.append(row)
        if not isinstance(row, dict):
            continue
        for key, (source, start, decimal_mode) in specs.items():
            if key not in balances:
                balances[key] = Decimal(str(start)) if decimal_mode else float(start)
            raw = row.get(source, 0) or 0
            try:
                delta = Decimal(str(raw)) if decimal_mode else float(raw)
            except (TypeError, ValueError, InvalidOperation):
                delta = Decimal(0) if decimal_mode else 0.0
            balances[key] = balances[key] + delta
            row[key] = balances[key]
    return out


def _build_layout(node: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Build the render-ready layout fragment for one level (visibility-aware).

    Mirrors the data shape: ``header`` (own fields), ``groups`` (child fragment),
    ``details`` (leaf table columns per key), ``footer`` (child-level aggregate
    fields). Group keys with deeper nesting share a single child fragment built
    from the first nested key (documented limitation).
    """
    field_defs, group_nodes, options = split_layout_node(node)
    page_break = options.get("page_break")
    if page_break is not None and page_break not in ("before", "after"):
        raise LayoutError(f"Invalid $page_break (expected before|after): {page_break!r}", field="layout.$page_break")
    visible = _visible_fields(field_defs, rows)
    header = [format_field(k, field_defs[k]) for k in visible]
    _apply_color_domains(header, rows)
    _apply_spanner_spans(header)

    child_rows: dict[str, list[dict[str, Any]]] = {}
    for gkey in group_nodes:
        kids: list[dict[str, Any]] = []
        for r in rows:
            kids.extend(_child_records(r, gkey))
        child_rows[gkey] = kids

    footer: list[dict[str, Any]] = []
    seen: set[str] = set()
    for gkey, sub in group_nodes.items():
        if not _has_nested_groups(sub):
            continue
        sub_fields, _sg, _so = split_layout_node(sub)
        for f in _visible_fields(sub_fields, child_rows[gkey]):
            if sub_fields[f].get("aggregate") and f not in seen:
                seen.add(f)
                footer.append(format_field(f, sub_fields[f]))

    child_layout = None
    nested_key = next((k for k, v in group_nodes.items() if _has_nested_groups(v)), None)
    if nested_key is not None:
        child_layout = _build_layout(group_nodes[nested_key], child_rows[nested_key])

    details: dict[str, Any] = {}
    captions: dict[str, str] = {}
    row_rules: dict[str, Any] = {}
    for gkey, sub in group_nodes.items():
        if _has_nested_groups(sub):
            continue
        sub_fields, _sg, sub_options = split_layout_node(sub)
        validate_image_fields(sub_fields, child_rows[gkey])
        caption = sub_options.get("caption")
        if caption is not None:
            if not isinstance(caption, str) or not caption.strip():
                raise ValueError(f"Invalid $caption for {gkey!r} (must be a non-empty string): {caption!r}")
            captions[gkey] = caption.strip()
        if sub_options.get("row_rules") is not None:
            from isis_report_lib.formatting import normalize_row_rules

            row_rules[gkey] = normalize_row_rules(sub_options["row_rules"], f"{gkey} row_rules")
        details[gkey] = [format_field(k, sub_fields[k]) for k in _visible_fields(sub_fields, child_rows[gkey])]
        _apply_color_domains(details[gkey], child_rows[gkey])
        _apply_spanner_spans(details[gkey])

    fragment: dict[str, Any] = {"header": header}
    if captions:
        fragment["captions"] = captions
    if row_rules:
        fragment["row_rules"] = row_rules
    if page_break is not None:
        fragment["page_break"] = page_break
    if child_layout is not None:
        fragment["groups"] = child_layout
    if details:
        fragment["details"] = details
    if footer:
        fragment["footer"] = footer
    return fragment
