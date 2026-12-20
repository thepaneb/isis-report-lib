# MCP server

`isis-report mcp` (or the `isis-report-mcp` console script) runs a minimal
[Model Context Protocol](https://modelcontextprotocol.io) server over stdio:
newline-delimited JSON-RPC on stdin/stdout. It uses only the Python standard
library, so no extra dependency is required, and an agent can render reports
without spawning the CLI.

## Configure an MCP client

```json
{
  "mcpServers": {
    "isis-report": {
      "command": "isis-report-mcp"
    }
  }
}
```

The equivalent with the main CLI is `"command": "isis-report", "args": ["mcp"]`.

## Tools

| Tool | Arguments | Result |
| --- | --- | --- |
| `render_html` | `payload` (JSON string) | the report HTML |
| `render_text` | `payload` | the visible-only plain-text export |
| `generate_csv` | `payload` | CSV text |
| `generate_markdown` | `payload` | GitHub-flavored Markdown |
| `generate_json` | `payload` | JSON dataset export |
| `generate_jsonl` | `payload` | one JSON object per line |
| `render_chart` | `spec` (chart spec object or JSON string) | the chart SVG |
| `payload_schema` | - | the payload JSON Schema |

The server implements `initialize`, `ping`, `tools/list` and `tools/call`;
notifications such as `notifications/initialized` are ignored, unknown methods
return `-32601` and malformed JSON returns `-32700`. The protocol revision is
`2025-06-18` (echoed when the client requests one).

## Errors

A failed tool returns `isError: true` with the plain message in
`content[0].text` (unchanged for existing clients). When the failure identifies
the offending field, `structuredContent` repeats the message and adds the field
path, for example `{"error": "...", "field": "meta.summary_side"}` or
`{"error": "...", "field": "sections.0.chart.values"}`. Parser and lookup errors
also report their field (`payload`, `spec` or `name`).

## Security

- Payloads are untrusted: every tool goes through the same validation, quotas
  and sanitization as the library, and a bad payload returns `isError: true`
  with a clear message instead of crashing the server.
- The server performs no network access and never exposes the Chromium PDF
  backend; the tools return text only.
- Payload paths, URLs, passwords and keys are never read; images are data URIs
  only.

## In-process use

`handle` and `serve` are also importable:

```python
from isis_report_lib.mcp import handle, serve

response = handle({"jsonrpc": "2.0", "id": 1, "method": "ping"})
assert response["result"] == {}
```
