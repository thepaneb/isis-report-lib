"""Field normalization, footnotes and value domains."""

from typing import Any

from isis_report_lib.errors import LayoutError
from isis_report_lib.layout.rows import evaluate_condition

AGGREGATIONS = ("sum", "count", "avg", "min", "max", "median", "distinct")


def format_field(name: str, field_def: dict[str, Any]) -> dict[str, Any]:
    """Normalize a field definition with defaults (label=name, alignment=left)."""
    out: dict[str, Any] = {
        "name": name,
        "label": field_def.get("label", name),
        "format_mask": field_def.get("format_mask", "str"),
        "alignment": field_def.get("alignment", "left"),
    }
    if field_def.get("cell_rules"):
        out["cell_rules"] = field_def["cell_rules"]
    if "missing_text" in field_def:
        out["missing_text"] = field_def["missing_text"]
    if "substitutions" in field_def:
        out["substitutions"] = field_def["substitutions"]
    if "footnote" in field_def:
        from isis_report_lib.formatting import normalize_footnote

        out["footnote"] = normalize_footnote(field_def["footnote"], f"field {name!r}")
    if "footnote_mark" in field_def:
        out["footnote_mark"] = field_def["footnote_mark"]
    if "color_scale" in field_def:
        from isis_report_lib.formatting import normalize_color_scale

        out["color_scale"] = normalize_color_scale(field_def["color_scale"], f"field {name!r}")
    if "data_bar" in field_def:
        if not isinstance(field_def["data_bar"], bool):
            raise LayoutError(
                f"Invalid data_bar for field {name!r} (must be true/false): {field_def['data_bar']!r}",
                field=f"layout.{name}.data_bar",
            )
        out["data_bar"] = field_def["data_bar"]
    if field_def.get("aggregate"):
        if field_def["aggregate"] not in AGGREGATIONS:
            raise LayoutError(
                f"Invalid aggregate for field {name!r} (expected one of {AGGREGATIONS}): {field_def['aggregate']!r}",
                field=f"layout.{name}.aggregate",
            )
        out["aggregate"] = field_def["aggregate"]
    if "markdown" in field_def:
        if not isinstance(field_def["markdown"], bool):
            raise LayoutError(
                f"Invalid markdown for field {name!r} (must be true/false): {field_def['markdown']!r}",
                field=f"layout.{name}.markdown",
            )
        out["markdown"] = field_def["markdown"]
    if "validation" in field_def:
        from isis_report_lib.formatting import normalize_validation

        out["validation"] = normalize_validation(field_def["validation"], f"field {name!r} validation")
    if "spanner" in field_def:
        spanner = field_def["spanner"]
        if not isinstance(spanner, str) or not spanner.strip():
            raise LayoutError(
                f"Invalid spanner for field {name!r} (must be a non-empty string): {spanner!r}",
                field=f"layout.{name}.spanner",
            )
        out["spanner"] = spanner.strip()
    if "width" in field_def:
        from isis_report_lib.formatting import normalize_column_width

        out["width"] = normalize_column_width(field_def["width"], f"field {name!r} width")
    if "hide_if_missing" in field_def:
        if not isinstance(field_def["hide_if_missing"], bool):
            raise LayoutError(
                f"Invalid hide_if_missing for field {name!r} (must be true/false): {field_def['hide_if_missing']!r}",
                field=f"layout.{name}.hide_if_missing",
            )
        out["hide_if_missing"] = field_def["hide_if_missing"]
    if "timezone" in field_def:
        timezone = field_def["timezone"]
        if not isinstance(timezone, str) or not timezone.strip():
            raise LayoutError(
                f"Invalid timezone for field {name!r} (must be a non-empty IANA name): {timezone!r}",
                field=f"layout.{name}.timezone",
            )
        timezone = timezone.strip()
        try:
            from zoneinfo import ZoneInfo

            ZoneInfo(timezone)
        except Exception:  # noqa: BLE001 - ZoneInfoNotFoundError/ValueError and missing tzdata
            raise LayoutError(
                f"Unknown timezone for field {name!r}: {timezone!r}",
                field=f"layout.{name}.timezone",
            ) from None
        out["timezone"] = timezone
    if "rounding" in field_def:
        from isis_report_lib.formatting import _ROUNDINGS

        if field_def["rounding"] not in _ROUNDINGS:
            raise LayoutError(
                f"Invalid rounding for field {name!r} (expected one of {sorted(_ROUNDINGS)}): {field_def['rounding']!r}",
                field=f"layout.{name}.rounding",
            )
        out["rounding"] = field_def["rounding"]
    if "image" in field_def:
        if not isinstance(field_def["image"], bool):
            raise LayoutError(
                f"Invalid image for field {name!r} (must be true/false): {field_def['image']!r}",
                field=f"layout.{name}.image",
            )
        out["image"] = field_def["image"]
    for key in ("tooltip", "tooltip_field"):
        if key in field_def:
            value = field_def[key]
            if not isinstance(value, str) or not value.strip():
                raise LayoutError(
                    f"Invalid {key} for field {name!r} (must be a non-empty string): {value!r}",
                    field=f"layout.{name}.{key}",
                )
            out[key] = value.strip()
    if "decimal" in field_def:
        if not isinstance(field_def["decimal"], bool):
            raise LayoutError(
                f"Invalid decimal for field {name!r} (must be true/false): {field_def['decimal']!r}",
                field=f"layout.{name}.decimal",
            )
        out["decimal"] = field_def["decimal"]
    return out


def collect_footnotes(fragment: dict[str, Any]) -> list[tuple[str, str]]:
    """Collect ``(mark, text)`` footnotes from a normalized layout fragment.

    Walks header, detail tables, nested groups, footer and summary in render
    order. Entries without an assigned mark are skipped so rendering never
    shows a dangling reference (marks come from ``assign_report_footnotes``).
    """
    found: list[tuple[str, str]] = []
    seen: set[str] = set()

    def take(fields: Any) -> None:
        if not isinstance(fields, list):
            return
        for f in fields:
            note = f.get("footnote") if isinstance(f, dict) else None
            if isinstance(note, dict) and note.get("mark") and note.get("mark") not in seen:
                seen.add(note["mark"])
                found.append((note["mark"], note.get("text", "")))

    def visit(frag: Any) -> None:
        if not isinstance(frag, dict):
            return
        take(frag.get("header"))
        details = frag.get("details")
        if isinstance(details, dict):
            for key in details:
                take(details[key])
        groups = frag.get("groups")
        if isinstance(groups, dict):
            visit(groups)
        take(frag.get("footer"))

    if isinstance(fragment, dict):
        visit(fragment.get("groups", fragment))
        take(fragment.get("summary"))
    return found


def assign_report_footnotes(layout: dict[str, Any], sections: list[dict[str, Any]] | None = None) -> None:
    """Fill footnote marks across a prepared report (shared numbering, render order).

    Mutates only normalized structures owned by the pipeline (fresh copies).
    """
    from isis_report_lib.formatting import assign_footnote_marks

    state: dict[str, Any] = {"used": set(), "by_text": {}, "auto": 0}

    def visit(frag: Any) -> None:
        if not isinstance(frag, dict):
            return
        if isinstance(frag.get("header"), list):
            assign_footnote_marks(frag["header"], state)
        details = frag.get("details")
        if isinstance(details, dict):
            for key in details:
                if isinstance(details[key], list):
                    assign_footnote_marks(details[key], state)
        groups = frag.get("groups")
        if isinstance(groups, dict):
            visit(groups)
        if isinstance(frag.get("footer"), list):
            assign_footnote_marks(frag["footer"], state)

    if isinstance(layout, dict):
        visit(layout.get("groups", layout))
        if isinstance(layout.get("summary"), list):
            assign_footnote_marks(layout["summary"], state)
    for section in sections or []:
        if not isinstance(section, dict):
            continue
        stype = section.get("type", "table")
        if stype == "table" and isinstance(section.get("layout"), dict):
            visit(section["layout"].get("groups", section["layout"]))
            if isinstance(section["layout"].get("summary"), list):
                assign_footnote_marks(section["layout"]["summary"], state)
        elif stype == "crosstab" and section.get("crosstab") is not None:
            ct = section["crosstab"]
            assign_footnote_marks([ct.row_field, ct.col_field, ct.measure_field], state)
        elif stype == "kpi" and isinstance(section.get("items"), list):
            assign_footnote_marks([i for i in section["items"] if isinstance(i, dict)], state)


def color_domain(values: list[Any]) -> list[float] | None:
    """Min/max over numeric values (bools/None skipped); None when empty."""
    numbers = [float(v) for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not numbers:
        return None
    return [min(numbers), max(numbers)]


_RELATIVE_RULE_KEYS = ("max", "min", "above_average")


def _has_relative_rule(rules: Any) -> bool:
    """True when a cell_rules list uses column-relative keys."""
    return isinstance(rules, list) and any(isinstance(rule, dict) and any(key in rule for key in _RELATIVE_RULE_KEYS) for rule in rules)


def _apply_spanner_spans(fields: list[dict[str, Any]]) -> None:
    """Mark consecutive columns sharing a ``spanner`` with its span count."""
    index = 0
    while index < len(fields):
        spanner = fields[index].get("spanner")
        if not spanner:
            index += 1
            continue
        end = index
        while end + 1 < len(fields) and fields[end + 1].get("spanner") == spanner:
            end += 1
        fields[index]["spanner_span"] = end - index + 1
        for position in range(index + 1, end + 1):
            fields[position]["spanner_continue"] = True
        index = end + 1


def _apply_color_domains(fields: list[dict[str, Any]], rows: list[dict[str, Any]]) -> None:
    """Attach each ``color_scale``/``data_bar``/relative-rule field's domain from sibling rows."""
    for f in fields:
        if not isinstance(f, dict):
            continue
        has_color_scale = "color_scale" in f
        has_data_bar = f.get("data_bar") is True
        has_relative = _has_relative_rule(f.get("cell_rules"))
        if not (has_color_scale or has_data_bar or has_relative):
            continue
        name = f["name"]
        numbers = [float(v) for r in rows if isinstance(r, dict) and isinstance(v := r.get(name), (int, float)) and not isinstance(v, bool)]
        if not numbers:
            continue
        domain = [min(numbers), max(numbers)]
        if has_color_scale:
            f["color_domain"] = domain
        if has_data_bar:
            f["data_domain"] = domain
        if has_relative:
            f["value_domain"] = [domain[0], domain[1], sum(numbers) / len(numbers)]


def _visible_fields(field_defs: dict[str, Any], rows: list[dict[str, Any]]) -> list[str]:
    """Visible field names, evaluating every ``visible_when`` condition in one row pass."""
    visible: list[bool] = []
    checks: list[tuple[int, dict[str, Any], str]] = []
    match_rule_fn: Any = None
    has_dict_rows: bool | None = None

    def any_dict_rows() -> bool:
        nonlocal has_dict_rows
        if has_dict_rows is None:
            has_dict_rows = any(isinstance(row, dict) for row in rows)
        return has_dict_rows

    for name, field_def in field_defs.items():
        if field_def.get("visible") is False:
            visible.append(False)
            continue
        condition = field_def.get("visible_when")
        if not condition:
            visible.append(True)
            continue
        field_path = f"layout.{name}.visible_when"
        if not isinstance(condition, dict) or "field" not in condition:
            raise LayoutError(f"Invalid visible_when condition: {condition!r}", field=field_path)
        scope = condition.get("scope", "any")
        if scope not in ("any", "all"):
            raise LayoutError(f"Invalid visible_when scope: {scope!r}", field=field_path)
        field = condition.get("field")
        if not isinstance(field, str):
            if any_dict_rows():
                raise ValueError(f"Condition needs a field name: {condition!r}")
            visible.append(scope == "all")
            continue
        if match_rule_fn is None:
            from isis_report_lib.formatting import match_rule as _match_rule

            match_rule_fn = _match_rule
        try:
            match_rule_fn(None, condition)
        except (TypeError, ValueError):
            if any_dict_rows():
                raise
        visible.append(scope == "all")
        checks.append((len(visible) - 1, condition, scope))
    if checks:
        active: list[list[Any]] = [
            [position, condition["field"], condition, scope == "any", False] for position, condition, scope in checks
        ]
        for row in rows:
            if not isinstance(row, dict):
                continue
            remaining = False
            for check in active:
                if check[4]:
                    continue
                matched = match_rule_fn(row.get(check[1]), check[2])
                if check[3]:
                    if matched:
                        visible[check[0]] = True
                        check[4] = True
                    else:
                        remaining = True
                else:
                    if not matched:
                        visible[check[0]] = False
                        check[4] = True
                    else:
                        remaining = True
            if not remaining:
                break
    return [name for name, flag in zip(field_defs, visible, strict=True) if flag]


def field_visible(field_def: dict[str, Any], rows: list[dict[str, Any]], field_name: str | None = None) -> bool:
    """Decide column visibility (``visible`` / ``visible_when`` with any/all scope)."""
    if field_def.get("visible") is False:
        return False
    condition = field_def.get("visible_when")
    if not condition:
        return True
    field_path = f"layout.{field_name}.visible_when" if field_name else None
    if not isinstance(condition, dict) or "field" not in condition:
        raise LayoutError(f"Invalid visible_when condition: {condition!r}", field=field_path)
    scope = condition.get("scope", "any")
    if scope not in ("any", "all"):
        raise LayoutError(f"Invalid visible_when scope: {scope!r}", field=field_path)
    matches = [evaluate_condition(r, condition) for r in rows if isinstance(r, dict)]
    return any(matches) if scope == "any" else all(matches)


def image_field_names(field_defs: dict[str, Any]) -> list[str]:
    """Names of fields marked ``image: true`` in declaration order."""
    return [name for name, definition in field_defs.items() if isinstance(definition, dict) and definition.get("image")]


def validate_image_rows(image_fields: list[str], rows: list[Any]) -> None:
    """Check image values for the given image field names (media gate)."""
    if not image_fields:
        return
    from isis_report_lib.media import normalize_image_src

    seen: dict[Any, None] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        for name in image_fields:
            value = row.get(name)
            if value is None:
                continue
            key = value if isinstance(value, str) else id(value)
            if key in seen:
                continue
            try:
                normalize_image_src(value, f"field {name!r} image")
            except ValueError as error:
                raise LayoutError(str(error), field=f"layout.{name}.image") from None
            seen[key] = None


def validate_image_fields(field_defs: dict[str, Any], rows: list[Any]) -> None:
    """Check that image fields hold valid data-URI images (media gate)."""
    validate_image_rows(image_field_names(field_defs), rows)
