"""JRXML migration scanner: starter payload plus unsupported-construct inventory.

This is a migration aid, not a JRXML renderer. It parses JRXML safely (no
DOCTYPE/entity declarations and no Java expression evaluation), derives a
starter payload from field, group, variable and pattern hints, and lists the
constructs that need manual porting.
"""

from __future__ import annotations

import re
from typing import Any

from isis_report_lib.errors import InputError

_FIELD_RE = re.compile(r"\$F\{([A-Za-z_][A-Za-z0-9_]*)\}")
_SIMPLE_FIELD_RE = re.compile(r"^\$F\{([A-Za-z_][A-Za-z0-9_]*)\}$")
_SIMPLE_VAR_RE = re.compile(r"^\$V\{([A-Za-z_][A-Za-z0-9_]*)\}$")
_SIMPLE_PARAM_RE = re.compile(r"^\$P\{[A-Za-z_][A-Za-z0-9_]*\}$")

_CALCULATION_AGGREGATES = {
    "sum": "sum",
    "average": "avg",
    "avg": "avg",
    "count": "count",
    "distinctcount": "distinct",
    "distinct": "distinct",
    "min": "min",
    "max": "max",
    "median": "median",
}

_INVENTORY_HINTS = {
    "scriptlet": "Move Java scriptlet logic to the application or a plugin.",
    "subreport": "Merge the subreport into sections or render it separately.",
    "barcode": "Generate the barcode/QR outside and pass a data URI (or use qr_code()).",
    "crosstab": "Map to a crosstab section.",
    "chart": "Map to an inline SVG chart section (or a native XLSX chart).",
    "expression": "Rewrite the Java expression in application code or declarative parameters.",
    "parameter": "Map the parameter to meta or an application-level input.",
    "query": "Run the query in the application and pass rows as data.",
    "image": "Convert the image source to a data URI; paths and URLs are never read from payloads.",
    "absolute-layout": "Replace x/y/width/height band positioning with flow layout, columns and page breaks.",
}


def _local(tag: Any) -> str:
    """Local XML tag name without a namespace."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _text(element: Any, limit: int = 200) -> str:
    """Normalized element text (whitespace collapsed and truncated)."""
    value = " ".join("".join(element.itertext()).split())
    if len(value) > limit:
        return value[: limit - 3] + "..."
    return value


def _child(element: Any, name: str) -> Any | None:
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _label(name: str) -> str:
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).replace("_", " ").strip()
    if not text:
        return name
    return text[0].upper() + text[1:]


def _snake(name: str) -> str:
    text = re.sub(r"(?<!^)(?=[A-Z])", "_", name).replace("-", "_")
    text = re.sub(r"[^A-Za-z0-9_]", "_", text)
    text = re.sub(r"_+", "_", text).strip("_").lower()
    return text or "group"


def _class_mask(field_class: str | None) -> str:
    lower = (field_class or "").lower()
    if any(token in lower for token in ("int", "long", "short", "byte")):
        return "int"
    if any(token in lower for token in ("bigdecimal", "double", "float")):
        return "float"
    if any(token in lower for token in ("date", "timestamp", "instant", "time")):
        return "date"
    if "boolean" in lower:
        return "bool"
    return "str"


def _pattern_mask(pattern: str | None) -> str | None:
    """Map a simple Jasper pattern to a mask, keeping numeric patterns literal."""
    if not pattern:
        return None
    value = pattern.strip()
    if not value:
        return None
    if "%" in value:
        return "percent"
    if any(symbol in value for symbol in ("¤", "$", "€", "£", "¥")):
        return "currency"
    letters = [char for char in value if char.isalpha()]
    if letters and any(char in "yMdHms" for char in letters) and not any(char.isdigit() for char in value):
        return "date"
    return value


def _truncate(value: str, limit: int = 200) -> str:
    text = " ".join(value.split())
    if len(text) > limit:
        return text[: limit - 3] + "..."
    return text


def _inventory(inventory: list[dict[str, str]], kind: str, element: str, detail: str) -> None:
    inventory.append(
        {
            "kind": kind,
            "element": element,
            "detail": _truncate(detail),
            "hint": _INVENTORY_HINTS[kind],
        }
    )


def _title(root: Any) -> str:
    name = (root.get("name") or "").strip()
    if name:
        return name
    for element in root.iter():
        if _local(element.tag) != "title":
            continue
        for child in element.iter():
            if _local(child.tag) == "staticText":
                text_element = _child(child, "text")
                text = _text(text_element) if text_element is not None else ""
                if text:
                    return text
    return "Migrated report"


def jrxml_to_payload(data: bytes | str) -> dict[str, Any]:
    """Scan JRXML and return ``{"payload": starter_payload, "inventory": [...]}``.

    Rejects DOCTYPE/entity declarations before parsing and never evaluates Java
    expressions. Raises :class:`InputError` with ``field="jrxml"`` for invalid
    or hostile input.
    """
    import xml.etree.ElementTree as element_tree

    from isis_report_lib.service import DEFAULT_LIMITS

    if isinstance(data, str):
        raw = data.encode("utf-8")
    elif isinstance(data, (bytes, bytearray)):
        raw = bytes(data)
    else:
        raise InputError("Invalid JRXML input (expected bytes or text)", field="jrxml")
    if len(raw) > DEFAULT_LIMITS["max_bytes"]:
        raise InputError(
            f"JRXML input is {len(raw)} bytes, exceeding the {DEFAULT_LIMITS['max_bytes']} byte limit",
            field="jrxml",
        )
    upper = raw.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise InputError("JRXML with a DOCTYPE or entity declarations is not accepted", field="jrxml")
    try:
        root = element_tree.fromstring(raw)  # noqa: S314 - DOCTYPE/entity declarations are rejected above
    except element_tree.ParseError as error:
        raise InputError(f"Invalid JRXML: {error}", field="jrxml") from error
    if _local(root.tag) != "jasperReport":
        raise InputError("Invalid JRXML (root element must be <jasperReport>)", field="jrxml")

    fields: dict[str, dict[str, Any]] = {}
    field_classes: dict[str, str] = {}
    patterns: dict[str, str] = {}
    variable_fields: dict[str, str] = {}

    def ensure_field(name: str, class_hint: str | None = None) -> dict[str, Any] | None:
        clean = name.strip()
        if not clean:
            return None
        if clean not in fields:
            fields[clean] = {"label": _label(clean), "format_mask": _class_mask(class_hint)}
            field_classes[clean] = class_hint or ""
        elif class_hint and not field_classes.get(clean):
            field_classes[clean] = class_hint
            fields[clean]["format_mask"] = _class_mask(class_hint)
        return fields[clean]

    # Field declarations, then variables (aggregates and variable hints).
    for element in root.iter():
        tag = _local(element.tag)
        if tag == "field":
            ensure_field(element.get("name") or "", element.get("class"))
        elif tag == "variable":
            name = (element.get("name") or "").strip()
            expression_element = _child(element, "variableExpression")
            expression = _text(expression_element, limit=400) if expression_element is not None else ""
            simple = _SIMPLE_FIELD_RE.match(expression)
            variable_class = element.get("class")
            if simple:
                field_name = simple.group(1)
                variable_fields[name] = field_name
                field = ensure_field(field_name, variable_class)
                calculation = (element.get("calculation") or "").strip().lower()
                aggregate = _CALCULATION_AGGREGATES.get(calculation)
                if field is not None and aggregate:
                    field["aggregate"] = aggregate
                    if "bigdecimal" in (variable_class or "").lower() and aggregate in ("sum", "avg"):
                        field["decimal"] = True

    # Groups and their expression field hints.
    raw_groups: list[dict[str, Any]] = []
    for element in root.iter():
        if _local(element.tag) != "group":
            continue
        name = (element.get("name") or f"group{len(raw_groups) + 1}").strip()
        expression_element = _child(element, "groupExpression")
        expression = _text(expression_element, limit=400) if expression_element is not None else ""
        refs = _FIELD_RE.findall(expression)
        for field_name in refs:
            ensure_field(field_name)
        raw_groups.append({"name": name, "refs": refs, "expression": expression})

    # Text-field pattern hints (including variables mapped to a field).
    for element in root.iter():
        if _local(element.tag) != "textField":
            continue
        pattern = element.get("pattern")
        if not pattern:
            continue
        expression_element = _child(element, "textFieldExpression")
        expression = _text(expression_element, limit=400) if expression_element is not None else ""
        field_match = _SIMPLE_FIELD_RE.match(expression)
        var_match = _SIMPLE_VAR_RE.match(expression)
        target = field_match.group(1) if field_match else (variable_fields.get(var_match.group(1)) if var_match else None)
        if target:
            ensure_field(target)
            patterns[target] = pattern
    for field_name, pattern in patterns.items():
        mask = _pattern_mask(pattern)
        if mask and field_name in fields:
            fields[field_name]["format_mask"] = mask

    # Build the starter layout: a nested group skeleton when groups exist.
    group_fields_used: set[str] = set()
    group_layers: list[tuple[str, list[str]]] = []
    used_keys: set[str] = set()
    for group in raw_groups:
        key = _snake(group["name"])
        suffix = 2
        while key in used_keys:
            key = f"{_snake(group['name'])}_{suffix}"
            suffix += 1
        used_keys.add(key)
        refs = [ref for ref in group["refs"] if ref in fields]
        group_fields_used.update(refs)
        group_layers.append((key, refs))
    remaining = [name for name in fields if name not in group_fields_used]
    layout: dict[str, Any] = {}
    if group_layers:
        previous_key = ""
        previous_node: dict[str, Any] = {}
        for position, (key, refs) in enumerate(reversed(group_layers)):
            node: dict[str, Any] = {ref: fields[ref] for ref in refs}
            if position == 0:
                node.update({name: fields[name] for name in remaining})
            elif previous_key:
                node[previous_key] = previous_node
            previous_key, previous_node = key, node
        if previous_key:
            layout = {previous_key: previous_node}
    else:
        layout = dict(fields)

    # Inventory of constructs that need manual porting.
    inventory: list[dict[str, str]] = []
    positioned = 0
    for element in root.iter():
        tag = _local(element.tag)
        lower = tag.lower()
        if tag == "scriptlet":
            _inventory(inventory, "scriptlet", tag, element.get("class") or _text(element))
        elif tag == "subreport":
            expression_element = _child(element, "subreportExpression")
            detail = _text(expression_element) if expression_element is not None else ""
            _inventory(inventory, "subreport", tag, detail)
        elif tag == "crosstab":
            _inventory(inventory, "crosstab", tag, "")
        elif lower == "chart" or lower.endswith("chart"):
            _inventory(inventory, "chart", tag, "")
        elif lower in ("barcode", "barcode4j", "qrcode") or "barcode" in lower:
            _inventory(inventory, "barcode", tag, element.get("class") or element.get("name") or "")
        elif tag == "parameter":
            _inventory(inventory, "parameter", tag, element.get("name") or "")
        elif tag == "queryString":
            _inventory(inventory, "query", tag, _text(element))
        elif tag == "image":
            expression_element = _child(element, "imageExpression")
            detail = _text(expression_element) if expression_element is not None else (element.get("href") or "")
            _inventory(inventory, "image", tag, detail)
        elif tag.endswith("Expression"):
            expression = _text(element, limit=400)
            if not expression:
                continue
            if _SIMPLE_FIELD_RE.match(expression) or _SIMPLE_VAR_RE.match(expression) or _SIMPLE_PARAM_RE.match(expression):
                continue
            _inventory(inventory, "expression", tag, expression)
        if tag == "reportElement" and any(element.get(attribute) is not None for attribute in ("x", "y", "width", "height")):
            positioned += 1
    if positioned:
        _inventory(inventory, "absolute-layout", "reportElement", f"{positioned} positioned elements use x/y/width/height")

    return {"payload": {"meta": {"title": _title(root)}, "layout": layout, "data": []}, "inventory": inventory}
