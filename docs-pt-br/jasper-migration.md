# Migrando do JasperReports

O JasperReports (.jrxml) é um motor de template orientado a páginas: você
descreve bandas, campos, expressões e estilos, e o motor faz o layout. O
`isis-report-lib` é data-first: você envia um payload (`meta` + `layout`/
`sections` + `data`) e escolhe a saída (PDF, HTML, XLSX, CSV, Markdown, JSON,
JSONL, Parquet ou texto). A tabela abaixo mapeia os conceitos usuais do JRXML.

| JasperReports | isis-report-lib |
|---|---|
| Template `.jrxml` | Payload (`meta` + `layout` ou `sections` + `data`); um template Jinja via `template_dir` quando precisar de marcação própria |
| `<parameter>` | Chave de `meta` ou opção de campo |
| `<field>` | Campo do `layout` (`label`, `format_mask`, `alignment`, ...) |
| `<variable calculation="Sum">` | Campo `aggregate: sum` (com `decimal: true` para dinheiro exato) |
| `<group>` | Grupo aninhado no `layout` |
| Banda de header do grupo | Campos do nível (`layout.<grupo>.<campo>`) |
| Banda de detalhe | Lista de detalhe (`layout.<grupo>.<filho>`) |
| Banda de summary | O footer de `aggregate` (ou `meta.summary_side`) |
| `<textField pattern="#,##0.00">` | `format_mask` com padrão literal (`#,##0.00`, `MM/yy`) mais `rounding` |
| Totais `BigDecimal` | Campo `decimal: true` (sum/avg e `running_balance`) |
| `printWhenExpression` | `$print_when`, `visible_when` ou `hide_if_missing` |
| Largura de coluna | Campo `width: "12ch"` (ou percentual) |
| Nova página por grupo | `$page_break: "before"` ou `"after"` |
| `<image>` de arquivo ou URL | Seção `image` com data URI (caminhos e URLs nunca são lidos) |
| `<barcode>` / QR | Gere fora e passe um data URI (ou `qr_code()` com o extra `[barcode]`) |
| `<crosstab>` | Seção `crosstab` |
| `<subreport>` | Entradas extras em `sections` (`table`, `text`, `kpi`, `chart`, `image`, `toc`, `html`) |
| JasperReports Server / agendador | CLI, imagem Docker ou GitHub Action |
| Expressões Java | Expressões Jinja (em sandbox) nos templates; dados do payload nunca são executados |
| Locale e formatos de data | `meta.locale` (Babel/CLDR) e os padrões de máscara |

## Exemplo

Um relatório JRXML com título, um grupo de pedidos, detalhe de itens e total do grupo:

```xml
<title><band height="40"><staticText><text>Orders</text></staticText></band></title>
<field name="order" class="java.lang.Integer"/>
<group name="OrderGroup">
  <groupExpression>$F{order}</groupExpression>
  <groupHeader><band height="20"><textField>$F{order}</textField></band></groupHeader>
  <detail><band height="20"><textField>$F{amount}</textField></band></detail>
  <groupFooter>
    <band height="20"><textField pattern="#,##0.00">
      <textFieldExpression>$V{OrderTotal}</textFieldExpression>
    </textField></band>
  </groupFooter>
</group>
```

vira:

```python
payload = {
    "meta": {"title": "Orders", "locale": "pt-BR"},
    "layout": {
        "orders": {
            "order": {"label": "Order", "format_mask": "int"},
            "items": {"amount": {"label": "Amount", "format_mask": "currency", "aggregate": "sum", "decimal": True}},
        }
    },
    "data": [{"orders": [{"order": 1, "items": [{"amount": 10.1}, {"amount": 20.2}]}]}],
}
generate_pdf(payload)
```

## O que muda

- **Bandas viram forma de dados.** Não existe uma lista de bandas orientada a
  páginas: grupos repetem header, detalhes e footer, e o motor cuida da
  paginação.
- **Sem linguagem de expressão sobre os dados.** Valores são formatados com
  máscaras e agregados; lógica (filtro, ordenação) usa os parâmetros
  declarativos (`$print_when`, `$order_by`, `visible_when`).
- **Imagens só como data URI**, por design: o renderizador nunca lê um caminho
  nem busca uma URL de um payload.

## O que não mapeia

- Código Java em expressões ou scriptlets: não há scripting embutido.
  Efeitos colaterais pertencem à aplicação que monta o payload.
- Posicionamento de banda em pixels: a saída é HTML/CSS, então o layout é de
  fluxo, não absoluto.
- Agendamento e repositório do servidor: use CLI, Docker ou a GitHub Action.

## Segurança

Expressões JRXML são código e rodam dentro da JVM. Aqui, dados do payload são
não confiáveis e escapados, e templates são Jinja em sandbox - veja
[STANDARDS](https://thepaneb.github.io/isis-report-lib/STANDARDS/) §3.2. Nunca
carregue templates de fonte não confiável.
