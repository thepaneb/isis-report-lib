# Custom templates and components

Pass `template_dir=...` (or CLI `--template-dir`) to layer your own Jinja
templates over the bundled ones. The package ships `components.jinja` with
reusable macros:

```jinja
{% from 'components.jinja' import cover, disclaimer, kpi_grid, signature_block %}
{{ cover('Annual report', subtitle='2026', company='ACME', lines=[('Period', 'FY26')]) }}
{{ kpi_grid([{'label': 'Revenue', 'value': 1234.5, 'format_mask': 'currency'}], fmt) }}
{{ signature_block('Gil Barboza', role='CFO', date='2026-12-17') }}
{{ disclaimer('Figures are unaudited.') }}
```

Macros receive their data as arguments (imported macros do not see the caller
context); `fmt` is the report's locale-aware formatter.


## Custom fonts with data-URI `@font-face`

Templates can inject styles into `<head>` with `{% block head %}`; the block
renders after the bundled stylesheet, so a `:root` override of `--custom-font`
wins. Embed the font as a base64 data URI in the template (the payload never
contains paths or URLs):

```python
from base64 import b64encode
from pathlib import Path

font = b64encode(Path("brand.woff2").read_bytes()).decode("ascii")
template = """{% extends 'tabular.jinja' %}
{% block head %}
<style>
@font-face {
  font-family: 'Brand Sans';
  src: url('data:font/woff2;base64,__FONT__') format('woff2');
  font-weight: 400 700;
  font-style: normal;
}
:root { --custom-font: 'Brand Sans', Arial, sans-serif; }
</style>
{% endblock %}
"""
Path("templates").mkdir(exist_ok=True)
Path("templates/brand.jinja").write_text(template.replace("__FONT__", font), encoding="utf-8")
```

```bash
isis-report generate report.toon -o report.pdf --template-dir templates --template-name brand.jinja
```

Extend `sections.jinja` instead of `tabular.jinja` for composed documents.
WOFF2 keeps the template small; include only the weights you use and make
sure the font license allows embedding. Chromium embeds and subsets the font
in the PDF; email clients often ignore data-URI `@font-face`, so always keep a
fallback stack such as `Arial, sans-serif`.

## Lint a template

`isis-report lint` (and `lint_template`) resolves the template and its
`extends`/`include`/`import` dependencies and reports the variables it reads
that the rendering context does not provide. The known context is `dataset`,
`layout`, `meta`, `fmt`, `cellstyle`, `rowstyle`, `partstyle`, `interactive`,
`sanitize`, `zip`, Jinja globals and imported macros.

```bash
isis-report lint templates/brand.jinja --input report.json
isis-report lint templates/brand.jinja --json
```

`--input` binds the payload metadata; `--json` prints `{template, variables,
unknown_variables}`. The exit code is 0 when no unknown variables are found, 1
when unknown names are reported and 2 for syntax or missing-template errors.

```python
from isis_report_lib import lint_template

lint = lint_template("brand.jinja", "templates")
assert lint.unknown_variables == []
```

`isis-report validate` combines the payload, effective quotas and the selected
template in one report (`--template-dir`, `--template-name`, `--max-rows`,
`--max-bytes`, `--unlimited`, `--json`); in Python use
`validate_project_summary(payload, template_name="brand.jinja",
template_dir="templates", limits=...)`.

## Use a custom template over MCP

The MCP `render_html` tool accepts the same `template_dir`, `template_name`,
`inline_css` and `interactive` options as `render_html`:

```json
{
  "name": "render_html",
  "arguments": {
    "payload": "{...}",
    "template_dir": "templates",
    "template_name": "brand.jinja",
    "inline_css": false,
    "interactive": true
  }
}
```

`template_dir` is trusted local configuration (like `lint_template` and
`validate_payload`), never payload data. Lint or validate the template first,
and invalid option types report `structuredContent.field` (`template_dir`,
`template_name`, `inline_css`, `interactive`). The `render_report` prompt points
agents at these options.
