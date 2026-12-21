# Servidor MCP

`isis-report mcp` (ou o script de console `isis-report-mcp`) executa um servidor
mínimo do [Model Context Protocol](https://modelcontextprotocol.io) via stdio:
JSON-RPC delimitado por linhas em stdin/stdout. Usa apenas a biblioteca padrão
do Python, sem dependência extra, e permite que um agente renderize
relatórios sem disparar o CLI.

## Configurar um cliente MCP

```json
{
  "mcpServers": {
    "isis-report": {
      "command": "isis-report-mcp"
    }
  }
}
```

O equivalente com o CLI principal é `"command": "isis-report", "args": ["mcp"]`.

## Ferramentas

| Ferramenta | Argumentos | Resultado |
| --- | --- | --- |
| `render_html` | `payload` (string JSON), `template_dir`, `template_name`, `inline_css` e `interactive` opcionais | HTML do relatório (template Jinja customizado e opções de email/interatividade) |
| `render_text` | `payload` | exportação em texto puro só com o visível |
| `generate_csv` | `payload` | texto CSV |
| `generate_markdown` | `payload` | Markdown no formato GitHub |
| `generate_json` | `payload` | exportação JSON dos dados |
| `generate_jsonl` | `payload` | um objeto JSON por linha |
| `render_chart` | `spec` (objeto de spec de gráfico ou string JSON) | SVG do gráfico |
| `qr_code` | `value`, `scale`, `border`, `dark`, `light`, `error` (`l`/`m`/`q`/`h`) opcionais | texto SVG do QR code (precisa do extra `[barcode]`/segno) |
| `payload_schema` | - | JSON Schema do payload |
| `lint_template` | `template` (nome ou arquivo), `template_dir` opcional, `payload` | JSON `{template, variables, unknown_variables}` |
| `inspect_pdf_structure` | `pdf_base64`, `password` opcional, `format` (`json` ou `text`) | árvore de estrutura JSON ou texto indentado |
| `diff` | `left`, `right` (strings JSON de payload), `format` e `context` opcionais | diff unificado ou `identical` |
| `diff_payloads` | igual a `diff` | alias de `diff` (mesmo diff unificado ou `identical`) |
| `validate_payload` | `payload`, `template_name`, `template_dir`, `max_rows` e `max_bytes` opcionais | relatório JSON consolidado (`valid`, resumo do payload, `limits` efetivos, `template` variáveis/desconhecidas, `errors`) |
| `export_xlsx` | `payload` | JSON `{mime_type, size, base64}` da pasta `.xlsx` (precisa do extra `[xlsx]`) |
| `export_docx` | `payload` | JSON `{mime_type, size, base64}` do documento Word `.docx` (precisa do extra `[docx]`) |
| `write_parquet` | `payload`, `table` opcional | JSON `{mime_type, size, base64}` de uma tabela Parquet (precisa do extra `[arrow]`) |

`render_html` mapeia para `render_html(payload, ...)` e aceita `template_dir`/
`template_name` opcionais (templates Jinja customizados, veja
[Templates e componentes customizados](custom-templates.md)), `inline_css`
(HTML amigável para email; precisa do extra `[email]`) e `interactive` (script
de ordenação/filtro, só HTML). `template_dir` é configuração local confiável,
nunca payload; tipos de opção inválidos reportam `structuredContent.field`
(`template_dir`, `template_name`, `inline_css`, `interactive`).

`export_xlsx`, `export_docx` e `write_parquet` retornam bytes em memória em
base64 com as mesmas quotas e erros com campo; a ausência de um extra opcional
retorna `isError: true` com a dica de instalação.

`qr_code` envolve `qr_code()` e devolve texto SVG; usa o extra opcional
`[barcode]` (segno), e a ausência do extra retorna `isError: true` com a dica de
instalação. Opções inválidas reportam caminhos em `structuredContent.field`
(`value`, `scale`, `border`, `dark`, `light`, `error`).

O servidor implementa `initialize`, `ping`, `tools/list`, `tools/call`,
`resources/list`, `resources/read`, `prompts/list` e `prompts/get`;
notificações como `notifications/initialized` são ignoradas, métodos
desconhecidos retornam `-32601`, recursos ou prompts desconhecidos retornam
`-32602` e JSON malformado retorna `-32700`. A revisão do protocolo é
`2025-06-18` (repetida quando o cliente pede uma).

## Recursos e prompts

`initialize` anuncia as capabilities `resources` e `prompts`. Dois recursos
estão disponíveis: `isis-report://skill` (`text/markdown`, o `SKILL.md`
embutido de `agent_skill()`) e `isis-report://payload-schema`
(`application/schema+json`, o JSON Schema do payload). O prompt `render_report`
aceita um argumento opcional `format` (`html` por padrão) e devolve uma
mensagem do usuário que aponta o agente para esses recursos, pede um payload
válido com `meta`/`layout`/`data` coerentes, direciona para a ferramenta MCP
do formato solicitado e, para HTML, menciona as opções de template customizado
(`template_dir`/`template_name`, `inline_css`, `interactive`) de `render_html`.

## Ferramentas de inspeção e validação

Chame `validate_payload` primeiro para conferir payloads não confiáveis antes
de renderizar. Com `template_name`, `template_dir`, `max_rows` e `max_bytes`
opcionais ele devolve um relatório JSON consolidado (resumo do payload, limites
efetivos, variáveis/desconhecidas do template e erros; `template_dir` é
configuração local confiável, nunca payload). Achados de template retornam
`isError: false` com `valid: false` e `errors`, enquanto falhas de payload/quota
continuam erros de ferramenta com `structuredContent.field`. `lint_template`
confere templates Jinja personalizados e dependências contra o contexto de
renderização (veja
[Templates e componentes customizados](custom-templates.md));
`inspect_pdf_structure` decodifica bytes PDF em base64 na memória e devolve a
árvore de estrutura marcada (veja [Depurando um PDF](debugging-pdf.md)); `diff`
e seu alias `diff_payloads` comparam as saídas HTML/CSV/texto/Markdown/JSON/JSONL
de dois payloads para revisão ou CI. Todas mantêm o contrato de erro
`structuredContent.field` e estão disponíveis em Python como
`validate_project_summary`, `validate_payload_summary`, `lint_template`,
`inspect_pdf_structure`, `structure_text` e no CLI `isis-report diff`; veja o
livro de receitas para um
[gate de validação em CI](cookbook.md#ci-validation-gate) (JSON do CLI mais
`validate_payload` via MCP) e uma
[nota híbrida Factur-X](cookbook.md#factur-x-hybrid-invoice) com XML CII
carregado pela aplicação.

## Erros

Uma ferramenta que falha retorna `isError: true` com a mensagem simples em
`content[0].text` (inalterada para clientes existentes). Quando a falha
identifica o campo ofensor, `structuredContent` repete a mensagem e acrescenta o
caminho do campo, por exemplo `{"error": "...", "field": "meta.summary_side"}`
ou `{"error": "...", "field": "sections.0.chart.values"}`. Erros de parser e de
busca também informam o campo (`payload`, `spec` ou `name`).

## Segurança

- Payloads são não confiáveis: toda ferramenta passa pela mesma validação,
  quotas e sanitização da biblioteca, e um payload inválido retorna
  `isError: true` com mensagem clara em vez de derrubar o servidor.
- O servidor não acessa a rede e nunca expõe o backend Chromium de PDF; as
  ferramentas de texto retornam texto e as de exportação binária retornam
  bytes em memória em base64 (`mime_type`, `size`, `base64`).
- Caminhos, URLs, senhas e chaves no payload nunca são lidos; imagens são
  data URIs apenas. `inspect_pdf_structure` decodifica bytes PDF em base64 na
  memória (`password` opcional na requisição) e nunca lê caminho ou URL.
- Opções de template customizado (`template_dir`/`template_name`) são
  configuração local confiável, nunca dados do payload (como
  `lint_template`/`validate_payload`); templates ficam dentro do ambiente Jinja
  em sandbox.

## Uso em processo

`handle` e `serve` também podem ser importados:

```python
from isis_report_lib.mcp import handle, serve

response = handle({"jsonrpc": "2.0", "id": 1, "method": "ping"})
assert response["result"] == {}
```
