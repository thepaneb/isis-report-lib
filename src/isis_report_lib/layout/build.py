"""The build_report pipeline: aggregates, running balance and layout building."""

from decimal import Decimal, InvalidOperation
from statistics import median
from typing import Any, NamedTuple

from isis_report_lib.errors import LayoutError
from isis_report_lib.layout.convert import _child_records, _is_group_node, split_layout_node
from isis_report_lib.layout.fields import (
    AGGREGATIONS,
    _apply_color_domains,
    _apply_spanner_spans,
    _visible_fields,
    format_field,
    image_field_names,
    validate_image_rows,
)
from isis_report_lib.layout.rows import filter_rows, sort_rows

_MISSING = object()


class _NodeInfo(NamedTuple):
    field_defs: dict[str, Any]
    field_names: tuple[str, ...]
    group_nodes: dict[str, Any]
    options: dict[str, Any]
    has_nested_groups: bool
    image_fields: list[str]


class _BuildState:
    """Per-report cache for parsed layout nodes and collected child rows."""

    __slots__ = ("nodes", "children")

    def __init__(self) -> None:
        self.nodes: dict[int, tuple[dict[str, Any], _NodeInfo]] = {}
        self.children: dict[tuple[int, str], tuple[list[dict[str, Any]], list[dict[str, Any]]]] = {}

    def parse(self, node: dict[str, Any]) -> _NodeInfo:
        key = id(node)
        cached = self.nodes.get(key)
        if cached is not None and cached[0] is node:
            return cached[1]
        field_defs, group_nodes, options = split_layout_node(node)
        info = _NodeInfo(
            field_defs=field_defs,
            field_names=tuple(field_defs),
            group_nodes=group_nodes,
            options=options,
            has_nested_groups=bool(group_nodes),
            image_fields=image_field_names(field_defs),
        )
        self.nodes[key] = (node, info)
        return info

    def child_rows(self, rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
        cache_key = (id(rows), key)
        cached = self.children.get(cache_key)
        if cached is not None and cached[0] is rows:
            return cached[1]
        kids: list[dict[str, Any]] = []
        for row in rows:
            kids.extend(_child_records(row, key))
        self.children[cache_key] = (rows, kids)
        return kids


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


def _aggregate_fields(rows: list[dict[str, Any]], specs: dict[str, tuple[str, bool]]) -> dict[str, Any]:
    """Compute several aggregates over the same sibling rows in one row pass."""
    if not specs:
        return {}
    numbers_by_field: dict[str, list[float]] = {}
    decimals_by_field: dict[str, list[Decimal]] = {}
    distinct_by_field: dict[str, set[Any]] = {}
    count_needed = False
    for field, (func, decimal_mode) in specs.items():
        if func not in AGGREGATIONS:
            raise ValueError(f"Unknown aggregate: {func!r} (expected one of {AGGREGATIONS})")
        if func == "count":
            count_needed = True
        elif func == "distinct":
            distinct_by_field[field] = set()
        elif decimal_mode and func in ("sum", "avg"):
            decimals_by_field[field] = []
        else:
            numbers_by_field[field] = []
    count = 0
    number_fields = list(numbers_by_field.items())
    decimal_fields = list(decimals_by_field.items())
    distinct_fields = list(distinct_by_field.items())
    if not decimal_fields and not distinct_fields and not count_needed:
        for row in rows:
            if not isinstance(row, dict):
                continue
            for field, number_bucket in number_fields:
                try:
                    number_bucket.append(float(row[field]))
                except (KeyError, TypeError, ValueError):
                    continue
    else:
        for row in rows:
            if not isinstance(row, dict):
                continue
            if count_needed:
                count += 1
            for field, decimal_bucket in decimal_fields:
                try:
                    decimal_bucket.append(Decimal(str(row[field])))
                except (KeyError, TypeError, ValueError, InvalidOperation):
                    continue
            for field, number_bucket in number_fields:
                try:
                    number_bucket.append(float(row[field]))
                except (KeyError, TypeError, ValueError):
                    continue
            for field, seen in distinct_fields:
                if field in row and row[field] is not None:
                    try:
                        seen.add(row[field])
                    except TypeError:
                        seen.add(str(row[field]))
    results: dict[str, Any] = {}
    for field, (func, _decimal_mode) in specs.items():
        if func == "count":
            results[field] = count
        elif func == "distinct":
            results[field] = len(distinct_by_field[field])
        elif field in decimals_by_field:
            decimals = decimals_by_field[field]
            if not decimals:
                results[field] = ""
            else:
                total = sum(decimals, Decimal(0))
                results[field] = total if func == "sum" else total / len(decimals)
        else:
            numbers = numbers_by_field[field]
            if not numbers:
                results[field] = ""
            elif func == "sum":
                results[field] = sum(numbers)
            elif func == "avg":
                results[field] = sum(numbers) / len(numbers)
            elif func == "median":
                results[field] = median(numbers)
            elif func == "min":
                results[field] = min(numbers)
            else:
                results[field] = max(numbers)
    return results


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
    state = _BuildState()
    root_info = state.parse(layout_raw)
    items = [_convert_item(record, layout_raw, state, root_info) for record in rows]
    inner = _build_layout(layout_raw, rows, state)
    collected, summary_defs = _collect_summary(rows, layout_raw, state)
    summary: dict[str, Any] | None = collected or None
    layout: dict[str, Any] = {"groups": inner}
    if summary_defs:
        layout["summary"] = [format_field(f, summary_defs[f]) for f in summary_defs]
    return {"groups": items, "summary": summary}, layout


def _collect_summary(
    rows: list[dict[str, Any]], node: dict[str, Any], _state: _BuildState | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Grand totals: aggregates declared at any level, computed over all rows at that path."""
    state = _state if _state is not None else _BuildState()
    info = state.parse(node)
    field_defs, group_nodes = info.field_defs, info.group_nodes
    specs = {f: (d["aggregate"], bool(d.get("decimal"))) for f, d in field_defs.items() if d.get("aggregate")}
    computed = _aggregate_fields(rows, specs)
    summary: dict[str, Any] = {}
    defs: dict[str, Any] = {}
    for f, d in field_defs.items():
        if d.get("aggregate"):
            value = computed[f]
            if value != "" and value is not None:
                summary[f] = value
                defs[f] = d
    for gkey, sub in group_nodes.items():
        kids = state.child_rows(rows, gkey)
        sub_summary, sub_defs = _collect_summary(kids, sub, state)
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


def _convert_item(
    record: dict[str, Any],
    node: dict[str, Any],
    _state: _BuildState | None = None,
    _info: _NodeInfo | None = None,
) -> dict[str, Any]:
    """Convert one raw record (recursive): fields, groups, detail tables + footers.

    A group key whose sub-layout declares deeper groups becomes nested ``groups``
    entries; a group key over a flat row list becomes a ``details`` table.
    Multiple tables per item are supported (e.g. products + fees).
    """
    state = _state if _state is not None else _BuildState()
    info = _info if _info is not None else state.parse(node)
    group_nodes = info.group_nodes
    fields: dict[str, Any] = {}
    for key in info.field_names:
        value = record.get(key, _MISSING)
        if value is not _MISSING:
            fields[key] = value
    if info.image_fields:
        validate_image_rows(info.image_fields, [record])
    if not group_nodes:
        return {"fields": fields}

    groups: list[dict[str, Any]] = []
    details: dict[str, Any] = {}
    footer_funcs: dict[str, tuple[str, bool]] = {}
    footer_rows: dict[str, list[dict[str, Any]]] = {}
    for key, sub_node in group_nodes.items():
        sub_info = state.parse(sub_node)
        children = _child_records(record, key)
        children = sort_rows(filter_rows(children, sub_node.get("$print_when")), sub_node.get("$order_by"))
        sub_fields = sub_info.field_defs
        children = _apply_running_balance(children, sub_fields)
        if sub_info.has_nested_groups:
            for f, d in sub_fields.items():
                if d.get("aggregate") and f not in footer_funcs:
                    footer_funcs[f] = (d["aggregate"], bool(d.get("decimal")))
                    footer_rows[f] = children
            for child in children:
                groups.append(_convert_item(child, sub_node, state, sub_info))
        else:
            table: dict[str, Any] = {"rows": children}
            footer_specs = {f: (d["aggregate"], bool(d.get("decimal"))) for f, d in sub_fields.items() if d.get("aggregate")}
            table_footer = _meaningful(_aggregate_fields(children, footer_specs))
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
    if footer_funcs:
        row_lists = {id(rows): rows for rows in footer_rows.values()}
        if len(row_lists) == 1:
            footer_values = _aggregate_fields(next(iter(row_lists.values())), footer_funcs)
        else:
            footer_values = {f: aggregate_values(footer_rows[f], f, func, decimal_mode) for f, (func, decimal_mode) in footer_funcs.items()}
    else:
        footer_values = {}
    computed_footer = _meaningful(footer_values)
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


def _build_layout(
    node: dict[str, Any],
    rows: list[dict[str, Any]],
    _state: _BuildState | None = None,
    _visible: list[str] | None = None,
) -> dict[str, Any]:
    """Build the render-ready layout fragment for one level (visibility-aware).

    Mirrors the data shape: ``header`` (own fields), ``groups`` (child fragment),
    ``details`` (leaf table columns per key), ``footer`` (child-level aggregate
    fields). Group keys with deeper nesting share a single child fragment built
    from the first nested key (documented limitation).
    """
    state = _state if _state is not None else _BuildState()
    info = state.parse(node)
    field_defs, group_nodes, options = info.field_defs, info.group_nodes, info.options
    page_break = options.get("page_break")
    if page_break is not None and page_break not in ("before", "after"):
        raise LayoutError(f"Invalid $page_break (expected before|after): {page_break!r}", field="layout.$page_break")
    visible = _visible if _visible is not None else _visible_fields(field_defs, rows)
    header = [format_field(k, field_defs[k]) for k in visible]
    _apply_color_domains(header, rows)
    _apply_spanner_spans(header)

    child_rows: dict[str, list[dict[str, Any]]] = {}
    for gkey in group_nodes:
        child_rows[gkey] = state.child_rows(rows, gkey)

    nested_key = next((k for k, v in group_nodes.items() if state.parse(v).has_nested_groups), None)
    nested_visible: list[str] | None = None
    footer: list[dict[str, Any]] = []
    seen: set[str] = set()
    for gkey, sub in group_nodes.items():
        sub_info = state.parse(sub)
        if not sub_info.has_nested_groups:
            continue
        sub_fields = sub_info.field_defs
        sub_visible = _visible_fields(sub_fields, child_rows[gkey])
        if gkey == nested_key:
            nested_visible = sub_visible
        for f in sub_visible:
            if sub_fields[f].get("aggregate") and f not in seen:
                seen.add(f)
                footer.append(format_field(f, sub_fields[f]))

    child_layout = None
    if nested_key is not None:
        child_layout = _build_layout(group_nodes[nested_key], child_rows[nested_key], state, nested_visible)

    details: dict[str, Any] = {}
    captions: dict[str, str] = {}
    row_rules: dict[str, Any] = {}
    for gkey, sub in group_nodes.items():
        sub_info = state.parse(sub)
        if sub_info.has_nested_groups:
            continue
        sub_fields, sub_options = sub_info.field_defs, sub_info.options
        validate_image_rows(sub_info.image_fields, child_rows[gkey])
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
