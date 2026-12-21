# Agent skill

The library ships an **Agent Skill** (`SKILL.md`, the format used by coding
assistants) that teaches an agent how to use it: the payload contract, masks
and parameters, PDF options, the security rules and the common pitfalls.

```bash
isis-report skill            # print it (pipe it into your agent)
isis-report skill -o SKILL.md
```

```python
from isis_report_lib import agent_skill

text = agent_skill()
```

It lives in the wheel at `isis_report_lib/assets/skills/isis-report/SKILL.md`,
so an installed package always carries the version matching the code.

## What it covers

- Quickstart and the `Report` facade.
- `meta` / `layout` / `sections` / `data`.
- Masks (including `time`/`datetime` and field `timezone`), aggregates and report parameters.
- Templates and the `components.jinja` macros (`cover`, `kpi_grid`,
  `signature_block`, `disclaimer`).
- PDF options (PDF/A, PDF/UA, attachments, encryption, metadata, reproducible
  and Factur-X/ZUGFeRD hybrid invoices), footer content (`meta.footer` or
  `layout.$footer` with static multiline text and an optional formatted
  first-record field; PDF pages, DOCX section footers and XLSX print
  footers), and the
  `isis-report generate` CLI flags (`--pdf-a`,
  `--pdf-ua-2`, `--attach`, env-only encryption and `--reproducible`).
- Consolidated validation (`validate_payload`, `validate_project_summary`, CLI
  `validate --json`), `lint_template`, `migrate jrxml`, `diff`/`diff_payloads`
  and PDF structure inspection.
- QR generation through `qr_code`, `isis-report qr`/`barcode` and MCP
  `qr_code` (optional `[barcode]` extra/segno).
- CLI payload inputs across `generate`/`render`/`serve`/`diff`/`validate`:
  JSON, JSONL, TOON, CSV, Markdown, Excel (`.xlsx`/`.xlsm` + `--sheet`),
  Parquet and XML, with `--input-format` overrides and batch/directory
  discovery.
- MCP binary exports (`export_xlsx`, `export_docx` with the optional `[docx]`
  extra, `write_parquet`) return base64 JSON with install hints.
- MCP custom template rendering: `render_html` accepts trusted local
  `template_dir`/`template_name`, `inline_css` and `interactive` with
  field-aware option errors, and the `render_report` prompt mentions them.
- DOCX options (`docx_options={"reproducible": True}`), async
  `agenerate_docx`/`agenerate_docx_from_toon` wrappers, `meta.style`/theme
  styling, repeating table headers and column widths.
- Security rules (untrusted data, no paths/URLs/passwords in payloads, quotas).
- Pitfalls (raw data without a layout, WeasyPrint limits, Factur-X PDF/A-3b,
  sign after encrypt).

The bundled skill links the cookbook recipes for a
[CI validation gate](how-to/cookbook.md#ci-validation-gate) and a
[Factur-X hybrid invoice](how-to/cookbook.md#factur-x-hybrid-invoice).
