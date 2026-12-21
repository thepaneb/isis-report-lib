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


## Fontes customizadas com `@font-face` em data URI

Templates podem injetar estilos no `<head>` com `{% block head %}`; o bloco
renderiza depois da folha de estilos do pacote, então um override de
`:root { --custom-font: ... }` prevalece. Embebe a fonte como data URI base64 no
template (o payload nunca contém caminhos ou URLs):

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

Estenda `sections.jinja` em vez de `tabular.jinja` para documentos compostos.
WOFF2 mantém o template pequeno; inclua apenas os pesos usados e confirme que a
licença da fonte permite embutir. O Chromium embute e faz subset da fonte no
PDF; clientes de email costumam ignorar `@font-face` em data URI, então
mantenha sempre uma pilha de fallback como `Arial, sans-serif`.

## Lint de template

`isis-report lint` (e `lint_template`) resolve o template e suas dependências
`extends`/`include`/`import` e reporta as variáveis lidas que o contexto de
renderização não fornece. O contexto conhecido é `dataset`, `layout`, `meta`,
`fmt`, `cellstyle`, `rowstyle`, `partstyle`, `interactive`, `sanitize`, `zip`,
globais do Jinja e macros importadas.

```bash
isis-report lint templates/brand.jinja --input report.json
isis-report lint templates/brand.jinja --json
```

`--input` vincula os metadados do payload; `--json` imprime `{template,
variables, unknown_variables}`. O código de saída é 0 sem variáveis desconhecidas,
1 quando nomes desconhecidos são reportados e 2 para erros de sintaxe ou
template ausente.

```python
from isis_report_lib import lint_template

lint = lint_template("brand.jinja", "templates")
assert lint.unknown_variables == []
```

O `isis-report validate` combina o payload, as quotas efetivas e o template
selecionado em um relatório (`--template-dir`, `--template-name`, `--max-rows`,
`--max-bytes`, `--unlimited`, `--json`); em Python use
`validate_project_summary(payload, template_name="brand.jinja",
template_dir="templates", limits=...)`.

## Usar um template customizado via MCP

A ferramenta MCP `render_html` aceita as mesmas opções `template_dir`,
`template_name`, `inline_css` e `interactive` de `render_html`:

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

`template_dir` é configuração local confiável (como `lint_template` e
`validate_payload`), nunca dados do payload. Faça lint ou valide o template
antes, e tipos de opção inválidos reportam `structuredContent.field`
(`template_dir`, `template_name`, `inline_css`, `interactive`). O prompt
`render_report` indica essas opções aos agentes.
