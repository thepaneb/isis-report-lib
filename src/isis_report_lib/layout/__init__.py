"""Hierarchical layout and data conversion into the template-ready format.

Input is the "raw" layout::

    {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Order", "format_mask": "int", "alignment": "right"},
            "items": {
                "qty": {"label": "Qty", "format_mask": "int", "alignment": "right", "aggregate": "sum"},
            },
        },
    }

Keys whose value is a dict **without** ``label`` are treated as nested groups.
Keys starting with ``$`` are reserved level options (``$print_when``, ``$order_by``).

Report parameters (Phase 1 + running balances):

- field ``"aggregate"``: ``sum`` | ``count`` | ``avg`` | ``min`` | ``max`` |
  ``median`` | ``distinct`` — computed over sibling rows into group
  ``footer``\\ s, detail ``tfoot`` and the grand summary (``distinct`` counts
  distinct non-``None`` values).
- field ``"footnote"``: ``"text"`` or ``{"mark", "text"}`` — numbered note
  (auto marks ``*†‡§‖¶`` then ``1, 2, …`` in render order); collected per
  report/section and exported to XLSX (``Notes`` sheet) and CSV (``# [mark]``).
- ``"source_note"`` (``meta``) / ``"source"`` (section) — provenance line
  under the report/section (``# [source]`` in CSV, ``Notes`` sheet in XLSX).
- field ``"color_scale"``: ``{"min": color, "max": color}`` — gradient cell
  fill by value (column domain computed at build time; explicit
  ``cell_rules`` backgrounds win). Field ``"data_bar": true`` adds in-cell
  bars to the HTML/PDF and native Excel data bars to the XLSX column.
  ``cell_rules`` may use the column-relative keys ``max``, ``min`` and
  ``above_average`` (the domain is computed at build time). Field
  ``"markdown": true`` renders a safe Markdown subset in HTML (bold, italic,
  code) while CSV/XLSX keep the plain text. Field ``"validation"`` adds Excel
  data validation (``{type: "list", values: [...]}`` or
  ``{type: "number", min?, max?}``). Field ``"spanner"`` groups consecutive
  columns under a shared header label (HTML and XLSX). Field ``"width"`` sets
  the column width (a number is a percentage, or a CSS length such as
  ``"12ch"``): HTML uses a ``colgroup``, XLSX maps ``ch`` exactly and scales
  ``%`` over the computed width. Field ``"hide_if_missing": true`` omits the
  field (label and value) from a group header/footer row when the record has no
  such key; other fields always render by name. A ``format_mask`` that is not a
  named mask is treated as a literal Babel pattern: ``"#,##0.00"`` (number) or
  ``"MM/yy"`` (date). Field ``"rounding"`` selects the Decimal rounding
  (``half_even`` default, ``half_up``, ``half_down``, ``up``, ``down``,
  ``ceiling``, ``floor``). Field ``"decimal": true`` makes ``sum``/``avg`` and
  ``running_balance`` accumulate with ``Decimal`` (from ``str(value)``) instead
  of floats. Fields ``"tooltip"`` (static text) and ``"tooltip_field"`` (another
  field's value) add a `title` attribute to the HTML cells.
Field ``"image": true`` renders a data-URI image value as an
  ``<img>`` in HTML/PDF (validated by the media gate; CSV/XLSX keep the label).
- ``meta.summary_side``: ``"top"`` | ``"bottom"`` (default) — grand summary
  placement.
- field ``"visible": false`` — drop the column; ``"visible_when": {condition}`` —
  drop it unless any/all rows match (``"scope": "any"``, default, or ``"all"``).
- ``"$print_when": {condition}`` — keep only matching rows at that level.
- ``"$order_by": [{"field": ..., "direction": "asc"|"desc"}]`` (or ``"field"``/``"-field"``
  shorthands) - sort rows at that level.
- ``"$page_break": "before" | "after"`` - force a page break before or after
  each group row of that level (PDF/HTML).
- ``"$caption": "text"`` on a detail list - caption rendered above its table.
- ``"$row_rules": [{"field": name, "equals"|..., "background"|"color"|"bold"|"italic"}]``
  on a detail list - the first matching rule styles the whole row (HTML and XLSX).
- field ``"running_balance": "<source field>"`` — cumulative sum of the source
  field in row order (new ``balance``-style columns, e.g. bank statements).

Conditions: ``{"field": name, "equals"|"not_equals"|"in"|"not_in"|"gt"|"gte"|"lt"|"lte"|"between"|"contains"|"is_null"|"not_null": value}``
or ``{"field": name, "is_null"|"not_null": true}``.

Missing data (explicit is faithful):

- field ``"missing_text"`` — display text for ``None`` values (default: blank).
- field ``"substitutions"`` — ``{raw: display}`` map applied before formatting.
- ``"empty_text"`` on a flat detail list — message shown instead of an empty
  table; also accepted as ``meta.empty_text`` (whole report) and on ``table``
  sections (``section["empty_text"]``).
"""

from isis_report_lib.layout.build import (
    _apply_running_balance,
    _build_layout,
    _collect_summary,
    _convert_item,
    _has_nested_groups,
    _meaningful,
    aggregate_values,
    build_report,
    template_header_layout,
)
from isis_report_lib.layout.convert import (
    _child_records,
    _is_field_def,
    _is_group_node,
    convert_data,
    convert_layout,
    infer_layout,
    is_template_format,
    split_layout_node,
)
from isis_report_lib.layout.fields import (
    _RELATIVE_RULE_KEYS,
    AGGREGATIONS,
    _apply_color_domains,
    _apply_spanner_spans,
    _has_relative_rule,
    _visible_fields,
    assign_report_footnotes,
    collect_footnotes,
    color_domain,
    field_visible,
    format_field,
)
from isis_report_lib.layout.rows import (
    _field_value,
    _sort_key,
    evaluate_condition,
    filter_rows,
    sort_rows,
)

__all__ = [
    "AGGREGATIONS",
    "_RELATIVE_RULE_KEYS",
    "_apply_color_domains",
    "_apply_running_balance",
    "_apply_spanner_spans",
    "_build_layout",
    "_child_records",
    "_collect_summary",
    "_convert_item",
    "_field_value",
    "_has_nested_groups",
    "_has_relative_rule",
    "_is_field_def",
    "_is_group_node",
    "_meaningful",
    "_sort_key",
    "_visible_fields",
    "aggregate_values",
    "assign_report_footnotes",
    "build_report",
    "collect_footnotes",
    "color_domain",
    "convert_data",
    "convert_layout",
    "evaluate_condition",
    "field_visible",
    "filter_rows",
    "format_field",
    "infer_layout",
    "is_template_format",
    "sort_rows",
    "split_layout_node",
    "template_header_layout",
]
