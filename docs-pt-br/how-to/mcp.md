# Servidor MCP

`isis-report mcp` (ou o script de console `isis-report-mcp`) executa um servidor
m\u00ednimo do [Model Context Protocol](https://modelcontextprotocol.io) via stdio:
JSON-RPC delimitado por linhas em stdin/stdout. Usa apenas a biblioteca padr\u00e3o
do Python, sem depend\u00eancia extra, e permite que um agente renderize
relat\u00f3rios sem disparar o CLI.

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

O equivalente com o CLI principal \u00e9 `"command": "isis-report", "args": ["mcp"]`.

## Ferramentas

| Ferramenta | Argumentos | Resultado |
| --- | --- | --- |
| `render_html` | `payload` (string JSON) | HTML do relat\u00f3rio |
| `render_text` | `payload` | exporta\u00e7\u00e3o em texto puro s\u00f3 com o vis\u00edvel |
| `generate_csv` | `payload` | texto CSV |
| `generate_markdown` | `payload` | Markdown no formato GitHub |
| `generate_json` | `payload` | exporta\u00e7\u00e3o JSON dos dados |
| `generate_jsonl` | `payload` | um objeto JSON por linha |
| `render_chart` | `spec` (objeto de spec de gr\u00e1fico ou string JSON) | SVG do gr\u00e1fico |
| `payload_schema` | - | JSON Schema do payload |

O servidor implementa `initialize`, `ping`, `tools/list` e `tools/call`;
notifica\u00e7\u00f5es como `notifications/initialized` s\u00e3o ignoradas, m\u00e9todos
desconhecidos retornam `-32601` e JSON malformado retorna `-32700`. A revis\u00e3o do
protocolo \u00e9 `2025-06-18` (repetida quando o cliente pede uma).

## Seguran\u00e7a

- Payloads s\u00e3o n\u00e3o confi\u00e1veis: toda ferramenta passa pela mesma valida\u00e7\u00e3o,
  quotas e sanitiza\u00e7\u00e3o da biblioteca, e um payload inv\u00e1lido retorna
  `isError: true` com mensagem clara em vez de derrubar o servidor.
- O servidor n\u00e3o acessa a rede e nunca exp\u00f5e o backend Chromium de PDF; as
  ferramentas retornam apenas texto.
- Caminhos, URLs, senhas e chaves no payload nunca s\u00e3o lidos; imagens s\u00e3o
  data URIs apenas.

## Uso em processo

`handle` e `serve` tamb\u00e9m podem ser importados:

```python
from isis_report_lib.mcp import handle, serve

response = handle({"jsonrpc": "2.0", "id": 1, "method": "ping"})
assert response["result"] == {}
```
