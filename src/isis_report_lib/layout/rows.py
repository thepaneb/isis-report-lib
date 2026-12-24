"""Row conditions, filtering and sorting."""

from typing import Any


def evaluate_condition(row: dict[str, Any], condition: dict[str, Any]) -> bool:
    """Evaluate a ``$print_when``/``visible_when`` condition against a row."""
    from isis_report_lib.formatting import match_rule

    field = condition.get("field")
    if not isinstance(field, str):
        raise ValueError(f"Condition needs a field name: {condition!r}")
    value = row.get(field) if isinstance(row, dict) else None
    return match_rule(value, condition)


def filter_rows(rows: list[dict[str, Any]], print_when: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Keep rows matching the ``$print_when`` condition (all rows when absent)."""
    if not print_when:
        return rows if isinstance(rows, list) else list(rows)
    if not isinstance(print_when, dict) or "field" not in print_when:
        raise ValueError(f"Invalid $print_when condition: {print_when!r}")
    return [r for r in rows if isinstance(r, dict) and evaluate_condition(r, print_when)]


def _field_value(row: dict[str, Any], field: str) -> Any:
    return row.get(field) if isinstance(row, dict) else None


def _sort_key(field: str):
    def key(row: dict[str, Any]):
        value = _field_value(row, field)
        # None sorts last; numbers before strings; mixed types never compare directly.
        if value is None:
            return (1, 0, "")
        if isinstance(value, (int, float)):
            return (0, 0, value)
        return (0, 1, str(value))

    return key


def sort_rows(rows: list[dict[str, Any]], order_by: Any) -> list[dict[str, Any]]:
    """Sort rows per ``$order_by`` (list of {field, direction} or "field"/"-field").

    Null values always sort last, regardless of direction.
    """
    if not order_by:
        return rows if isinstance(rows, list) else list(rows)
    specs = order_by if isinstance(order_by, list) else [order_by]
    result = list(rows)
    for spec in reversed(specs):  # stable sort: last key has lowest priority
        if isinstance(spec, dict):
            field, direction = spec.get("field"), spec.get("direction", "asc")
        elif isinstance(spec, str):
            field, direction = (spec[1:], "desc") if spec.startswith("-") else (spec, "asc")
        else:
            raise ValueError(f"Invalid $order_by spec: {spec!r}")
        if not isinstance(field, str):
            raise ValueError(f"Invalid $order_by spec (needs a field name): {spec!r}")
        if direction not in ("asc", "desc"):
            raise ValueError(f"Invalid sort direction: {direction!r}")
        result.sort(key=_sort_key(field))
        if direction == "desc":
            non_null = [r for r in result if _field_value(r, field) is not None]
            nulls = [r for r in result if _field_value(r, field) is None]
            result = non_null[::-1] + nulls
    return result
