"""Inspect a PDF's tagged structure tree (roles, alt text and MCIDs)."""

from __future__ import annotations

import json
from typing import Any

from isis_report_lib.pdf_processing.common import _MAX_STRUCTURE_DEPTH, _open_pdf_reader, _pdf_text


def _raw_get(dictionary: Any, key: str) -> Any:
    """Read ``key`` without resolving an indirect reference when pypdf supports it."""
    if not hasattr(dictionary, "get"):
        return None
    raw_get = getattr(dictionary, "raw_get", None)
    if callable(raw_get):
        try:
            return raw_get(key)
        except (KeyError, TypeError, ValueError):
            pass
    try:
        return dictionary.get(key)
    except (KeyError, TypeError, ValueError):
        return None


def _resolve(value: Any) -> Any:
    return value.get_object() if hasattr(value, "get_object") else value


def _structure_children(container: Any, seen: set[tuple[int, int]], depth: int) -> list[dict[str, Any]]:
    from pypdf.generic import DictionaryObject, IndirectObject

    if depth > _MAX_STRUCTURE_DEPTH:
        raise ValueError("structure tree is nested too deeply")
    raw_k = _raw_get(container, "/K")
    if raw_k is None:
        return []
    if isinstance(raw_k, IndirectObject):
        resolved_k = raw_k.get_object()
        items = list(resolved_k) if isinstance(resolved_k, (list, tuple)) else [raw_k]
    elif isinstance(raw_k, (list, tuple)):
        items = list(raw_k)
    else:
        items = [raw_k]
    nodes: list[dict[str, Any]] = []
    for item in items:
        if isinstance(item, IndirectObject):
            key = (int(item.idnum), int(getattr(item, "generation", 0) or 0))
            if key in seen:
                continue
            seen.add(key)
            obj = item.get_object()
            if isinstance(obj, DictionaryObject):
                nodes.append(_structure_node(obj, key, seen, depth + 1))
            elif isinstance(obj, int) and not isinstance(obj, bool):
                nodes.append({"mcid": int(obj)})
        elif isinstance(item, DictionaryObject):
            nodes.append(_structure_node(item, None, seen, depth + 1))
        elif isinstance(item, int) and not isinstance(item, bool):
            nodes.append({"mcid": int(item)})
    return nodes


def _structure_node(
    dictionary: Any,
    ref: tuple[int, int] | None,
    seen: set[tuple[int, int]],
    depth: int,
) -> dict[str, Any]:
    role_value = _resolve(_raw_get(dictionary, "/S"))
    role = str(role_value).lstrip("/") if role_value is not None else "Unknown"
    node: dict[str, Any] = {
        "object": f"{ref[0]} {ref[1]}" if ref else "0 0",
        "role": role,
    }
    for attribute, key in (("title", "/T"), ("alt", "/Alt"), ("actual_text", "/ActualText")):
        raw = _raw_get(dictionary, key)
        if raw is not None:
            resolved = _resolve(raw)
            if resolved is not None:
                node[attribute] = _pdf_text(resolved)
    children = _structure_children(dictionary, seen, depth)
    if children:
        node["children"] = children
    return node


def inspect_pdf_structure(pdf_bytes: bytes, *, password: str | None = None) -> list[dict[str, Any]]:
    """Return the PDF structure tree as nested dictionaries.

    Each element has ``object`` (``"id generation"`` or ``"0 0"`` for a direct
    dictionary), ``role`` (``/S`` without the leading slash), optional
    ``title``/``alt``/``actual_text`` and ``children``; marked-content items are
    ``{"mcid": n}``. An untagged PDF returns an empty list. Encrypted PDFs need
    ``password`` (permission-only files open without one); the password is never
    included in errors or logs.
    """
    from pypdf.generic import DictionaryObject

    reader, _was_encrypted = _open_pdf_reader(pdf_bytes, password)
    catalog = _resolve(reader.trailer.get("/Root"))
    if not isinstance(catalog, DictionaryObject):
        raise ValueError("cannot read the PDF catalog")
    raw_root = _raw_get(catalog, "/StructTreeRoot")
    if raw_root is None:
        return []
    root = _resolve(raw_root)
    if not isinstance(root, DictionaryObject):
        raise ValueError("invalid StructTreeRoot")
    return _structure_children(root, set(), 0)


def structure_text(structure: Any) -> str:
    """Indented text rendering of :func:`inspect_pdf_structure` output."""
    lines: list[str] = []

    def render(value: Any, depth: int) -> None:
        if isinstance(value, (list, tuple)):
            for item in value:
                render(item, depth)
            return
        if not isinstance(value, dict):
            return
        indent = "  " * depth
        if isinstance(value.get("mcid"), int) and not isinstance(value.get("mcid"), bool):
            lines.append(f"{indent}MCID {value['mcid']}\n")
            return
        role = value.get("role") if isinstance(value.get("role"), str) else "Unknown"
        line = f"{indent}{role}"
        if isinstance(value.get("title"), str):
            line += f" {json.dumps(value['title'], ensure_ascii=False)}"
        if isinstance(value.get("alt"), str):
            line += f" alt={json.dumps(value['alt'], ensure_ascii=False)}"
        lines.append(line + "\n")
        children = value.get("children")
        if isinstance(children, (list, tuple)):
            for child in children:
                render(child, depth + 1)

    render(structure, 0)
    return "".join(lines)
