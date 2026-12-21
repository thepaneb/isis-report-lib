"""Minimal Model Context Protocol server over stdio (stdlib only).

Implements the JSON-RPC subset an MCP client needs: ``initialize``, ``ping``,
``tools/list``, ``tools/call``, ``resources/list``, ``resources/read``,
``prompts/list`` and ``prompts/get``. The tools and resources wrap the library
entry points so an agent can render reports without spawning the CLI. The
transport is newline-delimited JSON: one message per line on stdin and one
response per line on stdout.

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
SKILL_RESOURCE_URI = "isis-report://skill"
SCHEMA_RESOURCE_URI = "isis-report://payload-schema"

_PAYLOAD_PROPERTIES = {
    "payload": {
        "type": "string",
        "description": "Report payload as a JSON string (object with meta/layout/data or sections).",
    }
}
_RENDER_HTML_PROPERTIES = {
    "payload": _PAYLOAD_PROPERTIES["payload"],
    "template_dir": {
        "type": "string",
        "description": "Trusted local custom template directory layered over the bundled templates.",
    },
    "template_name": {
        "type": "string",
        "description": "Template to render (default: tabular.jinja; sections payloads use sections.jinja when the default is kept).",
    },
    "inline_css": {
        "type": "boolean",
        "description": "Inline the stylesheet into style attributes for email clients (needs the [email] extra).",
    },
    "interactive": {
        "type": "boolean",
        "description": "Add the optional sort/filter script (HTML only).",
    },
}
_VALIDATE_PROPERTIES = {
    "payload": _PAYLOAD_PROPERTIES["payload"],
    "template_name": {
        "type": "string",
        "description": "Template to lint (default: tabular.jinja; sections payloads use sections.jinja when the default is kept).",
    },
    "template_dir": {
        "type": "string",
        "description": "Trusted local custom template directory layered over the bundled templates.",
    },
    "max_rows": {"type": "integer", "description": "Operator cap on data records (positive integer)."},
    "max_bytes": {"type": "integer", "description": "Operator cap on payload bytes (positive integer)."},
}
_DIFF_PROPERTIES = {
    "left": {"type": "string", "description": "First report payload as a JSON string."},
    "right": {"type": "string", "description": "Second report payload as a JSON string."},
    "format": {
        "type": "string",
        "enum": ["html", "csv", "text", "markdown", "json", "jsonl"],
        "description": "Output format to compare (default: html).",
    },
    "context": {"type": "integer", "description": "Context lines around each change (default: 3)."},
}
_QR_PROPERTIES = {
    "value": {"type": "string", "description": "Value to encode in the QR code."},
    "scale": {"type": "integer", "description": "Pixel size of each module (positive integer, default: 4)."},
    "border": {"type": "integer", "description": "Quiet zone in modules (non-negative integer, default: 2)."},
    "dark": {"type": "string", "description": "Foreground color (#rgb/#rrggbb or CSS color name, default: #0A2F46)."},
    "light": {"type": "string", "description": "Background color (#rgb/#rrggbb or CSS color name, default: #ffffff)."},
    "error": {"type": "string", "enum": ["l", "m", "q", "h"], "description": "Error-correction level (default: m)."},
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
        "Render the report HTML for a JSON payload (no browser needed), optionally with a trusted local custom template and email/interactive options.",
        _RENDER_HTML_PROPERTIES,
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
    _tool(
        "qr_code",
        "Generate a QR code as an SVG string from a value and optional scale, border, colors and error-correction level.",
        _QR_PROPERTIES,
        ["value"],
    ),
    _tool(
        "validate_payload",
        "Validate a JSON payload and its template and return one JSON report with the payload summary, effective limits, template variables/unknown variables and errors.",
        _VALIDATE_PROPERTIES,
        ["payload"],
    ),
    _tool(
        "write_parquet",
        "Generate a base64-encoded Parquet file for one table of a JSON payload.",
        {
            "payload": _PAYLOAD_PROPERTIES["payload"],
            "table": {"type": "string", "description": "Table key to export (default: the first table)."},
        },
        ["payload"],
    ),
    _tool("export_xlsx", "Generate a base64-encoded .xlsx workbook for a JSON payload.", _PAYLOAD_PROPERTIES, ["payload"]),
    _tool("export_docx", "Generate a base64-encoded Word .docx document for a JSON payload.", _PAYLOAD_PROPERTIES, ["payload"]),
    _tool("payload_schema", "Return the JSON Schema of the report payload."),
    _tool(
        "lint_template",
        "Lint a Jinja template against the rendering context (variables and unknown names).",
        {
            "template": {"type": "string", "description": "Template file or bundled template name (e.g. tabular.jinja)."},
            "template_dir": {"type": "string", "description": "Custom template directory layered over the bundled ones."},
            "payload": {"type": "string", "description": "Optional report payload JSON string used to bind metadata."},
        },
        ["template"],
    ),
    _tool(
        "inspect_pdf_structure",
        "Inspect a PDF structure tree from base64-encoded PDF bytes.",
        {
            "pdf_base64": {"type": "string", "description": "Base64-encoded PDF bytes."},
            "password": {"type": "string", "description": "Password for an encrypted PDF."},
            "format": {
                "type": "string",
                "enum": ["json", "text"],
                "description": "Output format (default: json).",
            },
        },
        ["pdf_base64"],
    ),
    _tool(
        "diff",
        "Compare the rendered outputs of two report payloads as a unified diff.",
        _DIFF_PROPERTIES,
        ["left", "right"],
    ),
    _tool(
        "diff_payloads",
        "Alias of diff: compare the rendered outputs of two report payloads as a unified diff.",
        _DIFF_PROPERTIES,
        ["left", "right"],
    ),
)


RESOURCES: tuple[dict[str, Any], ...] = (
    {
        "uri": SKILL_RESOURCE_URI,
        "name": "isis-report agent skill",
        "description": "Bundled SKILL.md guide for coding assistants.",
        "mimeType": "text/markdown",
    },
    {
        "uri": SCHEMA_RESOURCE_URI,
        "name": "report payload JSON Schema",
        "description": "JSON Schema of the report payload.",
        "mimeType": "application/schema+json",
    },
)

PROMPTS: tuple[dict[str, Any], ...] = (
    {
        "name": "render_report",
        "description": "Guide an agent to build a valid payload and render it with the isis-report tools.",
        "arguments": [
            {
                "name": "format",
                "description": "Requested output format (html, text, csv, markdown, json, jsonl, xlsx, parquet or docx).",
                "required": False,
            }
        ],
    },
)


def _success(ident: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def _error(ident: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": message}}


def _parse_payload(text: str, field: str = "payload") -> dict[str, Any]:
    if not text.strip():
        raise PayloadError("Missing payload (a JSON document is required)", field=field)
    try:
        loaded = json.loads(text)
    except json.JSONDecodeError as error:
        raise PayloadError(f"Invalid payload JSON: {error.msg}", field=field) from None
    if not isinstance(loaded, list):
        if not isinstance(loaded, dict):
            raise PayloadError("Invalid payload JSON (must be an object or an array)", field=field)
        return loaded
    return {"data": loaded}


def _template_options(arguments: dict[str, Any]) -> tuple[str, str | None]:
    template_name = arguments.get("template_name", "tabular.jinja")
    if template_name is None:
        template_name = "tabular.jinja"
    if not isinstance(template_name, str):
        raise PayloadError("Invalid template_name (must be a string)", field="template_name")
    template_name = template_name.strip() or "tabular.jinja"
    template_dir = arguments.get("template_dir")
    if template_dir is not None:
        if not isinstance(template_dir, str):
            raise PayloadError("Invalid template_dir (must be a string)", field="template_dir")
        template_dir = template_dir.strip() or None
    return template_name, template_dir


def _render_for_diff(payload: dict[str, Any], output_format: str) -> str:
    from isis_report_lib.api import (
        generate_csv,
        generate_json,
        generate_jsonl,
        generate_markdown,
        render_html,
        render_text,
    )

    if output_format == "html":
        return render_html(payload)
    if output_format == "csv":
        return generate_csv(payload)
    if output_format == "text":
        return render_text(payload)
    if output_format == "markdown":
        return generate_markdown(payload)
    if output_format == "json":
        return generate_json(payload)
    if output_format == "jsonl":
        return generate_jsonl(payload)
    raise PayloadError(f"Unknown diff format: {output_format!r} (expected html, csv, text, markdown, json or jsonl)", field="format")


def _parse_pdf_base64(value: Any) -> bytes:
    import base64
    import binascii

    if not isinstance(value, str) or not value.strip():
        raise PayloadError("Missing pdf_base64 (base64 PDF bytes are required)", field="pdf_base64")
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise PayloadError("Invalid pdf_base64 (malformed base64)", field="pdf_base64") from None
    if not raw:
        raise PayloadError("Invalid pdf_base64 (decoded bytes are empty)", field="pdf_base64")
    return raw


def _diff_tool(arguments: dict[str, Any]) -> str:
    import difflib

    raw_left = arguments.get("left")
    raw_right = arguments.get("right")
    left = _parse_payload(raw_left if isinstance(raw_left, str) else "", "left")
    right = _parse_payload(raw_right if isinstance(raw_right, str) else "", "right")
    output_format = arguments.get("format", "html")
    if not isinstance(output_format, str) or output_format not in ("html", "csv", "text", "markdown", "json", "jsonl"):
        raise PayloadError("Unknown diff format (expected html, csv, text, markdown, json or jsonl)", field="format")
    context = arguments.get("context", 3)
    if isinstance(context, bool) or not isinstance(context, int) or context < 0:
        raise PayloadError("Invalid context (expected a non-negative integer)", field="context")
    left_text = _render_for_diff(left, output_format)
    right_text = _render_for_diff(right, output_format)
    if left_text == right_text:
        return "identical"
    lines = list(
        difflib.unified_diff(
            left_text.splitlines(),
            right_text.splitlines(),
            fromfile="left",
            tofile="right",
            n=context,
            lineterm="",
        )
    )
    if not lines:
        lines = ["--- left", "+++ right", "@@ -1 +1 @@", f"-{left_text!r}", f"+{right_text!r}"]
    return "\n".join(lines)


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
        if name == "lint_template":
            from isis_report_lib.rendering import lint_template

            template = arguments.get("template")
            if not isinstance(template, str) or not template.strip():
                raise PayloadError("Missing template (a template name or file is required)", field="template")
            template_dir = arguments.get("template_dir")
            if template_dir is not None and not isinstance(template_dir, str):
                raise PayloadError("Invalid template_dir (must be a string)", field="template_dir")
            meta: dict[str, Any] = {}
            raw_payload = arguments.get("payload")
            if raw_payload is not None:
                payload = _parse_payload(raw_payload if isinstance(raw_payload, str) else "")
                raw_meta = payload.get("meta")
                if isinstance(raw_meta, dict):
                    meta = raw_meta
            lint = lint_template(template, template_dir, meta)
            return _tool_result(
                json.dumps(
                    {
                        "template": template,
                        "variables": lint.variables,
                        "unknown_variables": lint.unknown_variables,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        if name == "inspect_pdf_structure":
            from isis_report_lib.pdf_processing.structure import inspect_pdf_structure, structure_text

            pdf = _parse_pdf_base64(arguments.get("pdf_base64"))
            password = arguments.get("password")
            if password is not None and not isinstance(password, str):
                raise PayloadError("Invalid password (must be a string)", field="password")
            output_format = arguments.get("format", "json")
            if output_format not in ("json", "text"):
                raise PayloadError("Unknown structure format (expected json or text)", field="format")
            tree = inspect_pdf_structure(pdf, password=password)
            if output_format == "text":
                return _tool_result(structure_text(tree))
            return _tool_result(json.dumps(tree, ensure_ascii=False, indent=2))
        if name in ("diff", "diff_payloads"):
            return _tool_result(_diff_tool(arguments))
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
        if name == "qr_code":
            from isis_report_lib.codes import qr_code

            value = arguments.get("value")
            if not isinstance(value, str) or not value.strip():
                raise PayloadError("Missing QR value (a non-empty string is required)", field="value")
            return _tool_result(
                qr_code(
                    value,
                    scale=arguments.get("scale", 4),
                    border=arguments.get("border", 2),
                    dark=arguments.get("dark", "#0A2F46"),
                    light=arguments.get("light", "#ffffff"),
                    error=arguments.get("error", "m"),
                )
            )
        raw_payload = arguments.get("payload")
        payload = _parse_payload(raw_payload if isinstance(raw_payload, str) else "")
        if name == "validate_payload":
            from isis_report_lib.service import validate_project_summary

            template_name, template_dir = _template_options(arguments)
            limits: dict[str, int] = {}
            for key in ("max_rows", "max_bytes"):
                value = arguments.get(key)
                if value is None:
                    continue
                if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                    raise PayloadError(f"Invalid {key} (must be a positive integer)", field=key)
                limits[key] = value
            report = validate_project_summary(
                payload,
                template_name=template_name,
                template_dir=template_dir,
                limits=limits if limits else None,
            )
            non_template = [entry for entry in report["errors"] if entry["kind"] != "template"]
            if non_template:
                first_error = non_template[0]
                return _tool_error(first_error["message"], first_error.get("field"))
            return _tool_result(json.dumps(report, ensure_ascii=False, indent=2))
        from isis_report_lib.api import (
            generate_csv,
            generate_docx,
            generate_json,
            generate_jsonl,
            generate_markdown,
            generate_parquet,
            generate_xlsx,
            render_html,
            render_text,
        )

        if name == "render_html":
            from pathlib import Path

            from jinja2 import TemplateNotFound, TemplateSyntaxError

            from isis_report_lib.errors import TemplateError

            template_name, template_dir = _template_options(arguments)
            inline_css = arguments.get("inline_css", False)
            if not isinstance(inline_css, bool):
                raise PayloadError("Invalid inline_css (must be a boolean)", field="inline_css")
            interactive = arguments.get("interactive", False)
            if not isinstance(interactive, bool):
                raise PayloadError("Invalid interactive (must be a boolean)", field="interactive")
            try:
                return _tool_result(
                    render_html(
                        payload,
                        template_dir=template_dir,
                        template_name=template_name,
                        inline_css=inline_css,
                        interactive=interactive,
                    )
                )
            except TemplateNotFound:
                raise PayloadError(f"Template {template_name!r} not found", field="template_name") from None
            except TemplateSyntaxError as error:
                raise PayloadError(f"Template {template_name!r} has a syntax error: {error}", field="template_name") from None
            except TemplateError as error:
                field = "template_dir" if template_dir is not None and not Path(template_dir).is_dir() else "template_name"
                raise PayloadError(str(error), field=field) from None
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
        if name == "export_xlsx":
            return _binary_tool_result(
                generate_xlsx(payload),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        if name == "export_docx":
            return _binary_tool_result(
                generate_docx(payload),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        if name == "write_parquet":
            table = arguments.get("table")
            if table is not None and not isinstance(table, str):
                raise PayloadError("Invalid table (must be a string)", field="table")
            return _binary_tool_result(
                generate_parquet(payload, table=table or None),
                "application/vnd.apache.parquet",
            )
        raise PayloadError(f"Unknown tool: {name!r}", field="name")
    except ReportError as error:
        return _tool_error(str(error), error.field)
    except Exception as error:  # noqa: BLE001 - a tool failure must not break the server
        return _tool_error(str(error))


def _tool_result(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": False}


def _binary_tool_result(data: bytes, mime_type: str) -> dict[str, Any]:
    import base64

    payload = {
        "mime_type": mime_type,
        "size": len(data),
        "base64": base64.b64encode(data).decode("ascii"),
    }
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}], "structuredContent": payload, "isError": False}


def _tool_error(text: str, field: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"content": [{"type": "text", "text": text}], "isError": True}
    if field is not None:
        result["structuredContent"] = {"error": text, "field": field}
    return result


def _resource_content(uri: str) -> tuple[str, str] | None:
    if uri == SKILL_RESOURCE_URI:
        from isis_report_lib.skills import agent_skill

        return "text/markdown", agent_skill()
    if uri == SCHEMA_RESOURCE_URI:
        from isis_report_lib.inputs import payload_schema

        return "application/schema+json", json.dumps(payload_schema(), indent=2, ensure_ascii=False)
    return None


def _prompt_result(name: str, arguments: Any) -> dict[str, Any] | None:
    if name != "render_report":
        return None
    raw_format = arguments.get("format") if isinstance(arguments, dict) else None
    output_format = raw_format.strip() if isinstance(raw_format, str) else ""
    output_format = output_format or "html"
    text = (
        "You are preparing an isis-report-lib report. Read the "
        f"{SKILL_RESOURCE_URI} and {SCHEMA_RESOURCE_URI} resources, build a valid JSON payload "
        "with matching meta layout and data, validate it, then call the matching MCP tool for "
        f"the requested {output_format} output. For HTML with a custom template, pass the trusted "
        "local template_dir (and optional template_name, inline_css, interactive) to render_html "
        "after linting the template. Keep numbers, locale and currency consistent in meta."
    )
    return {
        "description": "Render a report with isis-report-lib",
        "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
    }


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
                "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
                "serverInfo": {"name": "isis-report", "version": __version__},
            },
        )
    if method == "ping":
        return _success(ident, {})
    if method == "tools/list":
        return _success(ident, {"tools": list(TOOLS)})
    if method == "tools/call":
        return _success(ident, _call_tool(params))
    if method == "resources/list":
        return _success(ident, {"resources": list(RESOURCES)})
    if method == "resources/read":
        uri = params.get("uri")
        if not isinstance(uri, str):
            return _error(ident, -32602, f"Unknown resource: {uri!r}")
        content = _resource_content(uri)
        if content is None:
            return _error(ident, -32602, f"Unknown resource: {uri!r}")
        mime_type, text = content
        return _success(ident, {"contents": [{"uri": uri, "mimeType": mime_type, "text": text}]})
    if method == "prompts/list":
        return _success(ident, {"prompts": list(PROMPTS)})
    if method == "prompts/get":
        name = params.get("name")
        result = _prompt_result(name if isinstance(name, str) else "", params.get("arguments"))
        if result is None:
            return _error(ident, -32602, f"Unknown prompt: {name!r}")
        return _success(ident, result)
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
