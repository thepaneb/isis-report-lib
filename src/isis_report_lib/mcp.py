"""Minimal Model Context Protocol server over stdio (stdlib only).

Implements the JSON-RPC subset an MCP client needs: ``initialize``, ``ping``,
``tools/list`` and ``tools/call``. The tools wrap the library entry points so
an agent can render reports without spawning the CLI. The transport is
newline-delimited JSON: one message per line on stdin and one response per
line on stdout.

Payloads are untrusted: every tool goes through the same validation, quotas
and sanitization as the library. The server performs no network access and
never exposes the Chromium PDF backend.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from typing import Any, TextIO

from isis_report_lib.errors import PayloadError, ReportError

PROTOCOL_VERSION = "2025-06-18"

_PAYLOAD_PROPERTIES = {
    "payload": {
        "type": "string",
        "description": "Report payload as a JSON string (object with meta/layout/data or sections).",
    }
}


def _schema(properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties or {},
        "required": required or [],
    }


def _tool(name: str, description: str, properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": _schema(properties, required),
    }


TOOLS: tuple[dict[str, Any], ...] = (
    _tool(
        "render_html",
        "Render the report HTML for a JSON payload (no browser needed).",
        _PAYLOAD_PROPERTIES,
        ["payload"],
    ),
    _tool("render_text", "Render the visible-only plain-text export.", _PAYLOAD_PROPERTIES, ["payload"]),
    _tool("generate_csv", "Generate CSV text for a JSON payload.", _PAYLOAD_PROPERTIES, ["payload"]),
    _tool(
        "generate_markdown",
        "Generate GitHub-flavored Markdown for a JSON payload.",
        _PAYLOAD_PROPERTIES,
        ["payload"],
    ),
    _tool("generate_json", "Generate a JSON dataset export for a JSON payload.", _PAYLOAD_PROPERTIES, ["payload"]),
    _tool("generate_jsonl", "Generate JSON Lines rows for a JSON payload.", _PAYLOAD_PROPERTIES, ["payload"]),
    _tool(
        "render_chart",
        "Render an SVG chart from a chart spec object (kind, labels, values, ...).",
        {"spec": {"type": "object", "description": "Chart spec (or a JSON string with the spec object)."}},
        ["spec"],
    ),
    _tool("payload_schema", "Return the JSON Schema of the report payload."),
)


def _success(ident: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def _error(ident: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": message}}


def _parse_payload(text: str) -> dict[str, Any]:
    if not text.strip():
        raise PayloadError("Missing payload (a JSON document is required)", field="payload")
    try:
        loaded = json.loads(text)
    except json.JSONDecodeError as error:
        raise PayloadError(f"Invalid payload JSON: {error.msg}", field="payload") from None
    if not isinstance(loaded, list):
        if not isinstance(loaded, dict):
            raise PayloadError("Invalid payload JSON (must be an object or an array)", field="payload")
        return loaded
    return {"data": loaded}


def _call_tool(params: Any) -> dict[str, Any]:
    if not isinstance(params, dict):
        params = {}
    raw_name = params.get("name")
    name = raw_name if isinstance(raw_name, str) else ""
    raw_arguments = params.get("arguments")
    arguments: dict[str, Any] = raw_arguments if isinstance(raw_arguments, dict) else {}
    try:
        if name == "payload_schema":
            from isis_report_lib.inputs import payload_schema

            return _tool_result(json.dumps(payload_schema(), indent=2, ensure_ascii=False))
        if name == "render_chart":
            spec = arguments.get("spec")
            if isinstance(spec, str):
                try:
                    spec = json.loads(spec)
                except json.JSONDecodeError as error:
                    raise PayloadError(f"Invalid chart spec JSON: {error.msg}", field="spec") from None
            if not isinstance(spec, dict):
                raise PayloadError("Missing chart spec (a JSON object is required)", field="spec")
            from isis_report_lib.charts import render_chart

            return _tool_result(render_chart(spec))
        raw_payload = arguments.get("payload")
        payload = _parse_payload(raw_payload if isinstance(raw_payload, str) else "")
        from isis_report_lib.api import (
            generate_csv,
            generate_json,
            generate_jsonl,
            generate_markdown,
            render_html,
            render_text,
        )

        if name == "render_html":
            return _tool_result(render_html(payload))
        if name == "render_text":
            return _tool_result(render_text(payload))
        if name == "generate_csv":
            return _tool_result(generate_csv(payload))
        if name == "generate_markdown":
            return _tool_result(generate_markdown(payload))
        if name == "generate_json":
            return _tool_result(generate_json(payload))
        if name == "generate_jsonl":
            return _tool_result(generate_jsonl(payload))
        raise PayloadError(f"Unknown tool: {name!r}", field="name")
    except ReportError as error:
        return _tool_error(str(error), error.field)
    except Exception as error:  # noqa: BLE001 - a tool failure must not break the server
        return _tool_error(str(error))


def _tool_result(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": False}


def _tool_error(text: str, field: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"content": [{"type": "text", "text": text}], "isError": True}
    if field is not None:
        result["structuredContent"] = {"error": text, "field": field}
    return result


def handle(message: Any) -> dict[str, Any] | None:
    """Handle one JSON-RPC message; return ``None`` for notifications."""
    if not isinstance(message, dict):
        return _error(None, -32600, "Invalid Request")
    if "id" not in message:
        return None
    ident = message.get("id")
    method = message.get("method")
    if not isinstance(method, str):
        return _error(ident, -32600, "Invalid Request")
    raw_params = message.get("params")
    params: dict[str, Any] = raw_params if isinstance(raw_params, dict) else {}
    if method == "initialize":
        from isis_report_lib import __version__

        requested = params.get("protocolVersion")
        version = requested if isinstance(requested, str) else PROTOCOL_VERSION
        return _success(
            ident,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "isis-report", "version": __version__},
            },
        )
    if method == "ping":
        return _success(ident, {})
    if method == "tools/list":
        return _success(ident, {"tools": list(TOOLS)})
    if method == "tools/call":
        return _success(ident, _call_tool(params))
    return _error(ident, -32601, f"Method not found: {method!r}")


def serve(reader: Iterable[str], writer: TextIO) -> None:
    """Serve MCP over a reader/writer pair (normally stdin/stdout)."""
    for line in reader:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as error:
            response: dict[str, Any] | None = _error(None, -32700, f"Parse error: {error.msg}")
        else:
            response = handle(message)
        if response is not None:
            writer.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
            writer.flush()


def main() -> int:
    """Console entry point: serve MCP on stdin/stdout."""
    try:
        serve(sys.stdin, sys.stdout)
    except KeyboardInterrupt:
        return 0
    except BrokenPipeError:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
