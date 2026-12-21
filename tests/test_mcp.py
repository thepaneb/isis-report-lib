"""MCP stdio server tests (stdlib JSON-RPC, no browser)."""

import base64
import io
import json

import pytest

from isis_report_lib.mcp import PROTOCOL_VERSION, TOOLS, handle, serve

PAYLOAD = {"meta": {"title": "Hi"}, "layout": {"a": {"label": "A"}}, "data": [{"a": 1}]}
PAYLOAD_TEXT = json.dumps(PAYLOAD)


def _call(name: str, arguments: dict) -> dict:
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert response is not None
    return response["result"]


def test_initialize_ping_and_notifications():
    response = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
    result = response["result"]
    assert result["protocolVersion"] == "2025-06-18"
    assert result["capabilities"] == {"tools": {}, "resources": {}, "prompts": {}}
    assert result["serverInfo"]["name"] == "isis-report"
    assert result["serverInfo"]["version"]
    default = handle({"jsonrpc": "2.0", "id": 2, "method": "initialize"})
    assert default["result"]["protocolVersion"] == PROTOCOL_VERSION
    assert handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert handle({"jsonrpc": "2.0", "method": "notifications/cancelled"}) is None
    assert handle({"jsonrpc": "2.0", "id": 3, "method": "ping"})["result"] == {}


def test_resources_and_prompts():
    from isis_report_lib import agent_skill, payload_schema
    from isis_report_lib.mcp import PROMPTS, RESOURCES, SCHEMA_RESOURCE_URI, SKILL_RESOURCE_URI

    listed = handle({"jsonrpc": "2.0", "id": 1, "method": "resources/list"})["result"]["resources"]
    assert listed == list(RESOURCES)
    assert {item["uri"] for item in listed} == {SKILL_RESOURCE_URI, SCHEMA_RESOURCE_URI}
    assert {item["mimeType"] for item in listed} == {"text/markdown", "application/schema+json"}

    skill = handle({"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {"uri": SKILL_RESOURCE_URI}})["result"]["contents"][0]
    assert skill["uri"] == SKILL_RESOURCE_URI and skill["mimeType"] == "text/markdown"
    assert skill["text"] == agent_skill()
    schema = handle({"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": SCHEMA_RESOURCE_URI}})["result"]["contents"][
        0
    ]
    assert schema["mimeType"] == "application/schema+json"
    assert json.loads(schema["text"]) == payload_schema()
    for params in ({"uri": "isis-report://missing"}, {}, {"uri": 123}):
        response = handle({"jsonrpc": "2.0", "id": 4, "method": "resources/read", "params": params})
        assert response["error"]["code"] == -32602 and "Unknown resource" in response["error"]["message"]

    prompts = handle({"jsonrpc": "2.0", "id": 5, "method": "prompts/list"})["result"]["prompts"]
    assert prompts == list(PROMPTS)
    assert prompts[0]["name"] == "render_report"
    assert prompts[0]["arguments"][0]["name"] == "format"
    assert "docx" in prompts[0]["arguments"][0]["description"]
    prompt = handle({"jsonrpc": "2.0", "id": 6, "method": "prompts/get", "params": {"name": "render_report"}})["result"]
    assert prompt["description"] == "Render a report with isis-report-lib"
    text = prompt["messages"][0]["content"]["text"]
    assert "isis-report://skill" in text and "isis-report://payload-schema" in text
    assert "requested html output" in text
    assert "template_dir" in text and "render_html" in text and "custom template" in text
    csv_prompt = handle(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "prompts/get",
            "params": {"name": "render_report", "arguments": {"format": " csv "}},
        }
    )["result"]
    assert "requested csv output" in csv_prompt["messages"][0]["content"]["text"]
    for params in ({"name": "missing"}, {}, {"name": 1}):
        response = handle({"jsonrpc": "2.0", "id": 8, "method": "prompts/get", "params": params})
        assert response["error"]["code"] == -32602 and "Unknown prompt" in response["error"]["message"]


def test_tools_list_and_jsonrpc_errors():
    tools = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert [tool["name"] for tool in tools] == [tool["name"] for tool in TOOLS]
    assert {tool["name"] for tool in tools} == {
        "render_html",
        "render_text",
        "generate_csv",
        "generate_markdown",
        "generate_json",
        "generate_jsonl",
        "render_chart",
        "validate_payload",
        "payload_schema",
        "lint_template",
        "inspect_pdf_structure",
        "diff",
        "diff_payloads",
        "write_parquet",
        "export_xlsx",
        "export_docx",
        "qr_code",
    }
    by_name = {tool["name"]: tool for tool in tools}
    assert by_name["render_html"]["inputSchema"]["required"] == ["payload"]
    assert set(by_name["render_html"]["inputSchema"]["properties"]) == {
        "payload",
        "template_dir",
        "template_name",
        "inline_css",
        "interactive",
    }
    assert by_name["render_chart"]["inputSchema"]["required"] == ["spec"]
    assert by_name["qr_code"]["inputSchema"]["required"] == ["value"]
    assert set(by_name["qr_code"]["inputSchema"]["properties"]) == {
        "value",
        "scale",
        "border",
        "dark",
        "light",
        "error",
    }
    assert by_name["validate_payload"]["inputSchema"]["required"] == ["payload"]
    assert set(by_name["validate_payload"]["inputSchema"]["properties"]) == {
        "payload",
        "template_name",
        "template_dir",
        "max_rows",
        "max_bytes",
    }
    assert by_name["payload_schema"]["inputSchema"]["required"] == []
    assert by_name["lint_template"]["inputSchema"]["required"] == ["template"]
    assert by_name["inspect_pdf_structure"]["inputSchema"]["required"] == ["pdf_base64"]
    assert by_name["diff"]["inputSchema"]["required"] == ["left", "right"]
    assert by_name["diff_payloads"]["inputSchema"] == by_name["diff"]["inputSchema"]
    assert by_name["export_xlsx"]["inputSchema"]["required"] == ["payload"]
    assert by_name["export_docx"]["inputSchema"]["required"] == ["payload"]
    assert by_name["write_parquet"]["inputSchema"]["required"] == ["payload"]
    unknown = handle({"jsonrpc": "2.0", "id": 4, "method": "nope"})
    assert unknown["error"]["code"] == -32601
    assert handle({"jsonrpc": "2.0", "id": 5})["error"]["code"] == -32600
    assert handle(["not", "an", "object"])["error"]["code"] == -32600


def test_tools_wrap_the_library_exports():
    expected = {
        "render_html": ("<html", "Hi"),
        "render_text": ("A", "REPORT DATA"),
        "generate_csv": ("A", "1"),
        "generate_markdown": ("# Hi", "| A |"),
        "generate_json": ('"title": "Hi"', '"tables"'),
        "generate_jsonl": ('"meta"', '"table"'),
    }
    for name, needles in expected.items():
        result = _call(name, {"payload": PAYLOAD_TEXT})
        assert result["isError"] is False, name
        text = result["content"][0]["text"]
        for needle in needles:
            assert needle in text, (name, needle, text[:400])
    schema_result = _call("payload_schema", {})
    assert schema_result["isError"] is False
    schema = json.loads(schema_result["content"][0]["text"])
    assert schema["title"] == "ReportPayload"
    chart = _call("render_chart", {"spec": {"kind": "bar", "labels": ["A", "B"], "values": [1, 2]}})
    assert chart["isError"] is False
    assert chart["content"][0]["text"].startswith("<svg")
    chart_text = _call("render_chart", {"spec": json.dumps({"kind": "line", "labels": ["A"], "values": [3]})})
    assert chart_text["isError"] is False
    assert "<polyline" in chart_text["content"][0]["text"]


def test_render_html_custom_template_options(tmp_path):
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "custom.jinja").write_text(
        "custom:{{ meta.title }}:{{ interactive }}:{{ dataset.groups | length }}",
        encoding="utf-8",
    )
    result = _call(
        "render_html",
        {
            "payload": PAYLOAD_TEXT,
            "template_dir": str(templates),
            "template_name": "custom.jinja",
            "interactive": True,
        },
    )
    assert result["isError"] is False
    assert result["content"][0]["text"] == "custom:Hi:True:1"

    interactive = _call("render_html", {"payload": PAYLOAD_TEXT, "interactive": True})
    assert interactive["isError"] is False
    assert "Filter table rows" in interactive["content"][0]["text"]

    defaults = _call("render_html", {"payload": PAYLOAD_TEXT, "template_dir": "  ", "template_name": "  "})
    assert defaults["isError"] is False and "<html" in defaults["content"][0]["text"]


def test_render_html_inline_css_option():
    pytest.importorskip("css_inline")
    result = _call("render_html", {"payload": PAYLOAD_TEXT, "inline_css": True})
    assert result["isError"] is False
    assert "var(" not in result["content"][0]["text"]


def test_render_html_option_errors_are_field_aware(tmp_path):
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "broken.jinja").write_text("{% if %}", encoding="utf-8")
    for arguments, field in [
        ({"payload": PAYLOAD_TEXT, "template_name": 1}, "template_name"),
        ({"payload": PAYLOAD_TEXT, "template_dir": 1}, "template_dir"),
        ({"payload": PAYLOAD_TEXT, "inline_css": "yes"}, "inline_css"),
        ({"payload": PAYLOAD_TEXT, "inline_css": 1}, "inline_css"),
        ({"payload": PAYLOAD_TEXT, "interactive": "yes"}, "interactive"),
        ({"payload": PAYLOAD_TEXT, "interactive": 1}, "interactive"),
        ({"payload": PAYLOAD_TEXT, "template_dir": str(templates / "missing")}, "template_dir"),
        ({"payload": PAYLOAD_TEXT, "template_dir": str(templates), "template_name": "missing.jinja"}, "template_name"),
        ({"payload": PAYLOAD_TEXT, "template_dir": str(templates), "template_name": "broken.jinja"}, "template_name"),
    ]:
        result = _call("render_html", arguments)
        assert result["isError"] is True, arguments
        assert result["structuredContent"]["field"] == field, (arguments, result)


def test_tool_errors_are_reported_without_crashing():
    cases = [
        ("render_html", {"payload": "{"}, "Invalid payload JSON"),
        ("render_html", {}, "Missing payload"),
        ("render_html", {"payload": '"scalar"'}, "must be an object or an array"),
        ("nope", {"payload": PAYLOAD_TEXT}, "Unknown tool"),
        ("render_chart", {"spec": {"kind": "nope"}}, "Unknown chart kind"),
        ("render_chart", {"spec": "[]"}, "Missing chart spec"),
        ("render_chart", {"spec": "{broken"}, "Invalid chart spec JSON"),
    ]
    for name, arguments, needle in cases:
        result = _call(name, arguments)
        assert result["isError"] is True, name
        assert needle in result["content"][0]["text"], (name, result)
    limited = {
        "meta": {"title": "T", "limits": {"max_rows": 1}},
        "data": [{"a": 1}, {"a": 2}],
    }
    result = _call("render_html", {"payload": json.dumps(limited)})
    assert result["isError"] is True
    assert "max_rows" in result["content"][0]["text"]


def test_qr_code_tool_renders_svg_and_validates_options(monkeypatch):
    import sys

    pytest.importorskip("segno")
    from isis_report_lib import qr_code

    arguments = {"value": "hello", "scale": 2, "border": 1, "dark": "#123456", "light": "#ffffff", "error": "h"}
    result = _call("qr_code", arguments)
    assert result["isError"] is False
    text = result["content"][0]["text"]
    assert text == qr_code("hello", scale=2, border=1, dark="#123456", light="#ffffff", error="h")
    assert text.startswith("<svg") and "#123456" in text

    for bad_arguments, field in [
        ({}, "value"),
        ({"value": ""}, "value"),
        ({"value": 3}, "value"),
        ({"value": "hello", "scale": 0}, "scale"),
        ({"value": "hello", "scale": True}, "scale"),
        ({"value": "hello", "border": -1}, "border"),
        ({"value": "hello", "error": "x"}, "error"),
        ({"value": "hello", "dark": "bad color;"}, "dark"),
        ({"value": "hello", "light": "not a color"}, "light"),
    ]:
        failure = _call("qr_code", bad_arguments)
        assert failure["isError"] is True, bad_arguments
        assert failure["structuredContent"]["field"] == field, (bad_arguments, failure)

    monkeypatch.setitem(sys.modules, "segno", None)
    missing = _call("qr_code", {"value": "hello"})
    assert missing["isError"] is True
    assert "barcode" in missing["content"][0]["text"]


def test_export_docx_tool_returns_base64_document_and_install_hint(monkeypatch):
    import sys

    docx = pytest.importorskip("docx")
    result = _call("export_docx", {"payload": PAYLOAD_TEXT})
    assert result["isError"] is False
    encoded = json.loads(result["content"][0]["text"])
    assert encoded["mime_type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    raw = base64.b64decode(encoded["base64"])
    assert encoded["size"] == len(raw)
    assert result["structuredContent"] == encoded
    document = docx.Document(io.BytesIO(raw))
    assert "Hi" in [paragraph.text for paragraph in document.paragraphs]

    limited = json.dumps({"meta": {"title": "T", "limits": {"max_rows": 1}}, "data": [{"a": 1}, {"a": 2}]})
    quota = _call("export_docx", {"payload": limited})
    assert quota["isError"] is True and "max_rows" in quota["content"][0]["text"]

    monkeypatch.setitem(sys.modules, "docx", None)
    missing = _call("export_docx", {"payload": PAYLOAD_TEXT})
    assert missing["isError"] is True
    assert "docx" in missing["content"][0]["text"]


def test_validate_payload_tool_summarizes_and_reports_fields(tmp_path):
    from isis_report_lib import validate_project_summary

    result = _call("validate_payload", {"payload": PAYLOAD_TEXT})
    assert result["isError"] is False
    assert json.loads(result["content"][0]["text"]) == validate_project_summary(PAYLOAD)
    summary = json.loads(result["content"][0]["text"])
    assert summary["valid"] is True and summary["title"] == "Hi" and summary["locale"] == "pt-BR"
    assert summary["tables"] == [{"key": "data", "rows": 1, "columns": ["a"]}]
    assert summary["summary"] == 0 and summary["sections"] == 0
    assert summary["limits"] == {"max_rows": 1_000_000, "max_bytes": 64 * 1024 * 1024}
    assert summary["template"]["name"] == "tabular.jinja" and summary["template"]["valid"] is True
    assert summary["errors"] == []
    invalid = _call("validate_payload", {"payload": '{"data":"nope"}'})
    assert invalid["isError"] is True
    assert invalid["structuredContent"]["field"] == "data"
    limited = _call(
        "validate_payload",
        {"payload": json.dumps({"meta": {"title": "T", "limits": {"max_rows": 1}}, "data": [{"a": 1}, {"a": 2}]})},
    )
    assert limited["isError"] is True
    assert limited["structuredContent"]["field"] == "meta.limits.max_rows"
    missing = _call("validate_payload", {})
    assert missing["isError"] is True
    assert missing["structuredContent"]["field"] == "payload"

    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "good.jinja").write_text("{{ dataset.groups | length }}", encoding="utf-8")
    (templates / "bad.jinja").write_text("{{ mystery }}{{ dataset.groups }}", encoding="utf-8")
    (templates / "broken.jinja").write_text("{% if %}", encoding="utf-8")
    bad = _call(
        "validate_payload",
        {
            "payload": PAYLOAD_TEXT,
            "template_name": "bad.jinja",
            "template_dir": str(templates),
            "max_rows": 10,
            "max_bytes": 4096,
        },
    )
    assert bad["isError"] is False
    report = json.loads(bad["content"][0]["text"])
    assert report["valid"] is False and report["title"] == "Hi"
    assert report["limits"] == {"max_rows": 10, "max_bytes": 4096}
    assert report["template"]["name"] == "bad.jinja"
    assert report["template"]["unknown_variables"] == ["mystery"]
    assert report["errors"][0]["kind"] == "template"
    good = _call("validate_payload", {"payload": PAYLOAD_TEXT, "template_name": "good.jinja", "template_dir": str(templates)})
    assert good["isError"] is False
    assert json.loads(good["content"][0]["text"])["valid"] is True
    broken = _call("validate_payload", {"payload": PAYLOAD_TEXT, "template_name": "broken.jinja", "template_dir": str(templates)})
    assert broken["isError"] is False
    broken_report = json.loads(broken["content"][0]["text"])
    assert broken_report["valid"] is False and broken_report["errors"][0]["field"] == "broken.jinja"
    sections = json.dumps({"meta": {"title": "S"}, "sections": [{"type": "text", "paragraphs": ["Hi"]}]})
    section_report = json.loads(_call("validate_payload", {"payload": sections})["content"][0]["text"])
    assert section_report["template"]["name"] == "sections.jinja"
    for args, field in [
        ({"payload": PAYLOAD_TEXT, "template_name": 1}, "template_name"),
        ({"payload": PAYLOAD_TEXT, "template_dir": 1}, "template_dir"),
        ({"payload": PAYLOAD_TEXT, "max_rows": 0}, "max_rows"),
        ({"payload": PAYLOAD_TEXT, "max_rows": True}, "max_rows"),
        ({"payload": PAYLOAD_TEXT, "max_bytes": "2"}, "max_bytes"),
    ]:
        error = _call("validate_payload", args)
        assert error["isError"] is True and error["structuredContent"]["field"] == field
    quota = _call(
        "validate_payload",
        {"payload": json.dumps({"meta": {"title": "T"}, "layout": {"a": {"label": "A"}}, "data": [{"a": 1}, {"a": 2}]}), "max_rows": 1},
    )
    assert quota["isError"] is True and quota["structuredContent"]["field"] == "meta.limits.max_rows"


def test_serve_reads_ndjson_and_skips_notifications():
    messages = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n",
        "\n",
        "{broken\n",
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n",
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "render_html", "arguments": {"payload": PAYLOAD_TEXT}},
            }
        )
        + "\n",
    ]
    writer = io.StringIO()
    serve(io.StringIO("".join(messages)), writer)
    responses = [json.loads(line) for line in writer.getvalue().splitlines()]
    assert len(responses) == 3
    assert responses[0] == {"jsonrpc": "2.0", "id": 1, "result": {}}
    assert responses[1]["id"] is None
    assert responses[1]["error"]["code"] == -32700
    assert responses[2]["id"] == 2
    assert responses[2]["result"]["isError"] is False
    assert "Hi" in responses[2]["result"]["content"][0]["text"]


def test_cli_mcp_subcommand(monkeypatch):
    from isis_report_lib import cli, mcp

    calls = []

    def fake_main() -> int:
        calls.append("mcp")
        return 0

    monkeypatch.setattr(mcp, "main", fake_main)
    assert cli.main(["mcp"]) == 0
    assert calls == ["mcp"]


def test_tools_call_handles_malformed_parameters():
    for params in ("not-a-dict", {"name": 123}, {"name": "render_html", "arguments": "nope"}):
        response = handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": params})
        assert response["result"]["isError"] is True


def test_mcp_main_serves_stdio_and_handles_interrupts(monkeypatch):
    from isis_report_lib import mcp

    stdin = io.StringIO('{"jsonrpc": "2.0", "id": 1, "method": "ping"}\n')
    stdout = io.StringIO()
    monkeypatch.setattr(mcp.sys, "stdin", stdin)
    monkeypatch.setattr(mcp.sys, "stdout", stdout)
    assert mcp.main() == 0
    assert json.loads(stdout.getvalue().strip()) == {"jsonrpc": "2.0", "id": 1, "result": {}}
    for error in (KeyboardInterrupt(), BrokenPipeError()):

        def fail(*args, error=error):
            raise error

        monkeypatch.setattr(mcp, "serve", fail)
        assert mcp.main() == 0


def test_tool_error_payload_includes_structured_field():
    payload = json.dumps({"meta": {"title": "T", "summary_side": "middle"}, "data": []})
    result = _call("render_html", {"payload": payload})
    assert result["isError"] is True
    assert result["structuredContent"]["field"] == "meta.summary_side"
    assert result["structuredContent"]["error"] == result["content"][0]["text"]
    chart = _call("render_chart", {"spec": {"kind": "nope"}})
    assert chart["structuredContent"]["field"] == "kind"
    missing = _call("render_html", {})
    assert missing["structuredContent"]["field"] == "payload"


def test_lint_template_and_inspect_pdf_structure_tools(tmp_path):
    template = tmp_path / "report.jinja"
    template.write_text("{% extends 'tabular.jinja' %}{% block content %}{{ missing_variable }}{% endblock %}", encoding="utf-8")
    lint = _call("lint_template", {"template": "report.jinja", "template_dir": str(tmp_path)})
    assert lint["isError"] is False
    report = json.loads(lint["content"][0]["text"])
    assert report["template"] == "report.jinja"
    assert "missing_variable" in report["unknown_variables"]
    bound = _call(
        "lint_template",
        {"template": "tabular.jinja", "payload": json.dumps({"meta": {"title": "T"}, "data": []})},
    )
    assert bound["isError"] is False
    assert json.loads(bound["content"][0]["text"])["unknown_variables"] == []
    missing = _call("lint_template", {})
    assert missing["isError"] is True and missing["structuredContent"]["field"] == "template"

    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    buffer = io.BytesIO()
    writer.write(buffer)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    structure = _call("inspect_pdf_structure", {"pdf_base64": encoded})
    assert structure["isError"] is False
    assert json.loads(structure["content"][0]["text"]) == []
    structure_text = _call("inspect_pdf_structure", {"pdf_base64": encoded, "format": "text"})
    assert structure_text["isError"] is False and structure_text["content"][0]["text"] == ""
    bad_pdf = _call("inspect_pdf_structure", {"pdf_base64": "not-base64!"})
    assert bad_pdf["isError"] is True and bad_pdf["structuredContent"]["field"] == "pdf_base64"
    bad_format = _call("inspect_pdf_structure", {"pdf_base64": encoded, "format": "xml"})
    assert bad_format["isError"] is True and bad_format["structuredContent"]["field"] == "format"
    bad_password = _call("inspect_pdf_structure", {"pdf_base64": encoded, "password": 1})
    assert bad_password["isError"] is True and bad_password["structuredContent"]["field"] == "password"


def test_diff_tool_formats_identical_and_errors():
    changed = {**PAYLOAD, "data": [{"a": 2}]}
    same = _call("diff", {"left": PAYLOAD_TEXT, "right": PAYLOAD_TEXT})
    assert same["isError"] is False and same["content"][0]["text"] == "identical"
    for output_format in ("html", "csv", "text", "markdown", "json", "jsonl"):
        result = _call("diff", {"left": PAYLOAD_TEXT, "right": json.dumps(changed), "format": output_format, "context": 0})
        assert result["isError"] is False, output_format
        text = result["content"][0]["text"]
        assert text.startswith("--- left\n+++ right\n@@"), (output_format, text[:200])
    bad_left = _call("diff", {"left": "{broken", "right": PAYLOAD_TEXT})
    assert bad_left["isError"] is True and bad_left["structuredContent"]["field"] == "left"
    missing_right = _call("diff", {"left": PAYLOAD_TEXT})
    assert missing_right["isError"] is True and missing_right["structuredContent"]["field"] == "right"
    bad_format = _call("diff", {"left": PAYLOAD_TEXT, "right": PAYLOAD_TEXT, "format": "xml"})
    assert bad_format["isError"] is True and bad_format["structuredContent"]["field"] == "format"
    bad_context = _call("diff", {"left": PAYLOAD_TEXT, "right": PAYLOAD_TEXT, "context": -1})
    assert bad_context["isError"] is True and bad_context["structuredContent"]["field"] == "context"


def test_diff_payloads_alias_matches_diff():
    changed = json.dumps({**PAYLOAD, "data": [{"a": 2}]})
    assert _call("diff_payloads", {"left": PAYLOAD_TEXT, "right": PAYLOAD_TEXT})["content"][0]["text"] == "identical"
    alias = _call("diff_payloads", {"left": PAYLOAD_TEXT, "right": changed, "format": "csv", "context": 1})
    direct = _call("diff", {"left": PAYLOAD_TEXT, "right": changed, "format": "csv", "context": 1})
    assert alias["isError"] is False
    assert alias["content"][0]["text"] == direct["content"][0]["text"]
    bad_left = _call("diff_payloads", {"left": "{broken", "right": PAYLOAD_TEXT})
    assert bad_left["isError"] is True and bad_left["structuredContent"]["field"] == "left"


def test_export_xlsx_tool_returns_base64_workbook():
    result = _call("export_xlsx", {"payload": PAYLOAD_TEXT})
    assert result["isError"] is False
    payload = json.loads(result["content"][0]["text"])
    assert payload == result["structuredContent"]
    assert payload["mime_type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    raw = base64.b64decode(payload["base64"])
    assert payload["size"] == len(raw) and raw.startswith(b"PK")


def test_write_parquet_tool_returns_base64_table_and_validates():
    pytest.importorskip("pyarrow")
    result = _call("write_parquet", {"payload": PAYLOAD_TEXT})
    assert result["isError"] is False
    payload = json.loads(result["content"][0]["text"])
    assert payload == result["structuredContent"]
    assert payload["mime_type"] == "application/vnd.apache.parquet"
    raw = base64.b64decode(payload["base64"])
    assert payload["size"] == len(raw) and raw.startswith(b"PAR1")
    selected = _call("write_parquet", {"payload": PAYLOAD_TEXT, "table": "data"})
    assert selected["isError"] is False
    unknown = _call("write_parquet", {"payload": PAYLOAD_TEXT, "table": "nope"})
    assert unknown["isError"] is True and "Unknown table" in unknown["content"][0]["text"]
    bad_table = _call("write_parquet", {"payload": PAYLOAD_TEXT, "table": 123})
    assert bad_table["isError"] is True and bad_table["structuredContent"]["field"] == "table"
