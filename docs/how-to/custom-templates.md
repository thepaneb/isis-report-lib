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
