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
| `render_html` | `payload` (JSON string), optional `template_dir`, `template_name`, `inline_css`, `interactive` | the report HTML (custom Jinja template and email/interactive options) |
| `render_text` | `payload` | the visible-only plain-text export |
| `generate_csv` | `payload` | CSV text |
| `generate_markdown` | `payload` | GitHub-flavored Markdown |
| `generate_json` | `payload` | JSON dataset export |
| `generate_jsonl` | `payload` | one JSON object per line |
| `render_chart` | `spec` (chart spec object or JSON string) | the chart SVG |
| `qr_code` | `value`, optional `scale`, `border`, `dark`, `light`, `error` (`l`/`m`/`q`/`h`) | SVG QR code text (needs `[barcode]` extra/segno) |
| `payload_schema` | - | the payload JSON Schema |
| `lint_template` | `template` (name or file), optional `template_dir`, `payload` | JSON `{template, variables, unknown_variables}` |
| `inspect_pdf_structure` | `pdf_base64`, optional `password`, `format` (`json` or `text`) | JSON structure tree or indented text |
| `diff` | `left`, `right` (payload JSON strings), optional `format`, `context` | unified diff or `identical` |
| `diff_payloads` | same as `diff` | alias of `diff` (same unified diff or `identical`) |
| `validate_payload` | `payload`, optional `template_name`, `template_dir`, `max_rows`, `max_bytes` | consolidated JSON report (`valid`, payload summary, effective `limits`, `template` variables/unknowns, `errors`) |
| `export_xlsx` | `payload` | JSON `{mime_type, size, base64}` of the `.xlsx` workbook (needs `[xlsx]` extra) |
| `export_docx` | `payload` | JSON `{mime_type, size, base64}` of the Word `.docx` document (needs `[docx]` extra) |
| `write_parquet` | `payload`, optional `table` | JSON `{mime_type, size, base64}` of one Parquet table (needs `[arrow]` extra) |

`render_html` maps to `render_html(payload, ...)` and accepts optional
`template_dir`/`template_name` (custom Jinja templates, see
[Custom templates](custom-templates.md)), `inline_css` (email-friendly HTML;
needs the `[email]` extra) and `interactive` (sort/filter script, HTML only).
`template_dir` is trusted local configuration, never payload; invalid option
types report `structuredContent.field` (`template_dir`, `template_name`,
`inline_css`, `interactive`).

`export_xlsx`, `export_docx` and `write_parquet` return base64-encoded
in-memory bytes with the same quotas and field-aware errors; a missing optional
extra returns `isError: true` with the install hint.

`qr_code` wraps `qr_code()` and returns SVG text; it uses the optional
`[barcode]` extra (segno), and a missing extra returns `isError: true` with the
install hint. Invalid options report `structuredContent.field` paths (`value`,
`scale`, `border`, `dark`, `light`, `error`).

The server implements `initialize`, `ping`, `tools/list`, `tools/call`,
`resources/list`, `resources/read`, `prompts/list` and `prompts/get`;
notifications such as `notifications/initialized` are ignored, unknown methods
return `-32601`, unknown resources or prompts return `-32602` and malformed
JSON returns `-32700`. The protocol revision is `2025-06-18` (echoed when the
client requests one).

## Resources and prompts

`initialize` advertises the `resources` and `prompts` capabilities. Two
resources are available: `isis-report://skill` (`text/markdown`, the bundled
`SKILL.md` from `agent_skill()`) and `isis-report://payload-schema`
(`application/schema+json`, the report payload JSON Schema). The
`render_report` prompt accepts an optional `format` argument (`html` by default)
and returns a user message that points the agent at those resources, asks for a
valid payload with matching `meta`/`layout`/`data`, directs it to the matching
MCP tool for the requested format and, for HTML, mentions the custom
template options (`template_dir`/`template_name`, `inline_css`, `interactive`)
of `render_html`.

## Inspection and validation tools

Call `validate_payload` first to check untrusted payloads before rendering.
With optional `template_name`, `template_dir`, `max_rows` and `max_bytes` it
returns one consolidated JSON report (payload summary, effective limits,
template variables/unknown variables and errors; `template_dir` is trusted
local configuration, never payload). Template findings return `isError: false`
with `valid: false` and `errors`, while payload/quota failures stay tool errors
with `structuredContent.field`. `lint_template` checks custom Jinja templates
and dependency targets against the rendering context (see
[Custom templates](custom-templates.md)); `inspect_pdf_structure` decodes
in-memory base64 PDF bytes and dumps the tagged structure tree (see
[Debugging a PDF](debugging-pdf.md)); `diff` and its alias `diff_payloads`
compare the rendered HTML/CSV/text/Markdown/JSON/JSONL outputs of two payloads
for review or CI. All of them keep the `structuredContent.field` error contract
and are available from Python as `validate_project_summary`,
`validate_payload_summary`, `lint_template`, `inspect_pdf_structure`,
`structure_text` and the `isis-report diff` CLI; see the cookbook for a
[CI validation gate](cookbook.md#ci-validation-gate) (CLI JSON plus MCP
`validate_payload`) and a
[Factur-X hybrid invoice](cookbook.md#factur-x-hybrid-invoice) with CII XML
loaded by the application.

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
  backend; text tools return text and the binary export tools return
  base64-encoded in-memory bytes (`mime_type`, `size`, `base64`).
- Payload paths, URLs, passwords and keys are never read from payloads; images
  are data URIs only. `inspect_pdf_structure` decodes in-memory base64 PDF bytes
  (optional `password` in the request) and never reads a path or URL.
- Custom template options (`template_dir`/`template_name`) are trusted local
  configuration, never payload data (like `lint_template`/`validate_payload`);
  templates stay inside the sandboxed Jinja environment.

## In-process use

`handle` and `serve` are also importable:

```python
from isis_report_lib.mcp import handle, serve

response = handle({"jsonrpc": "2.0", "id": 1, "method": "ping"})
assert response["result"] == {}
```
