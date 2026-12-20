# Templates e componentes customizados

Passe `template_dir=...` (ou `--template-dir` no CLI) para sobrepor seus
templates Jinja aos incluídos no pacote. O pacote traz `components.jinja` com
macros reutilizáveis:

```jinja
{% from 'components.jinja' import cover, disclaimer, kpi_grid, signature_block %}
{{ cover('Relatório anual', subtitle='2026', company='ACME', lines=[('Período', 'FY26')]) }}
{{ kpi_grid([{'label': 'Receita', 'value': 1234.5, 'format_mask': 'currency'}], fmt) }}
{{ signature_block('Gil Barboza', role='CFO', date='2026-12-17') }}
{{ disclaimer('Valores não auditados.') }}
```

As macros recebem os dados como argumentos (macros importadas não enxergam o
contexto de quem chama); `fmt` é o formatador do relatório ciente do locale.
