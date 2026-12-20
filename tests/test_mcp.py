"""MCP stdio server tests (stdlib JSON-RPC, no browser)."""

import io
import json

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
    assert result["capabilities"]["tools"] == {}
    assert result["serverInfo"]["name"] == "isis-report"
    assert result["serverInfo"]["version"]
    default = handle({"jsonrpc": "2.0", "id": 2, "method": "initialize"})
    assert default["result"]["protocolVersion"] == PROTOCOL_VERSION
    assert handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert handle({"jsonrpc": "2.0", "method": "notifications/cancelled"}) is None
    assert handle({"jsonrpc": "2.0", "id": 3, "method": "ping"})["result"] == {}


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
        "payload_schema",
    }
    by_name = {tool["name"]: tool for tool in tools}
    assert by_name["render_html"]["inputSchema"]["required"] == ["payload"]
    assert by_name["render_chart"]["inputSchema"]["required"] == ["spec"]
    assert by_name["payload_schema"]["inputSchema"]["required"] == []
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
