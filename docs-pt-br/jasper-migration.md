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
| Banda de page footer | `meta.footer` / `layout.$footer` (texto est�tico + campo opcional do primeiro registro formatado; p�ginas PDF, rodap�s de se��o DOCX, rodap� de impress�o XLSX) |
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

## Scanner inicial

`isis-report migrate jrxml report.jrxml -o payload.json` lê um arquivo JRXML
com segurança (declarações DOCTYPE/entidade são rejeitadas antes do parse;
expressões Java nunca são avaliadas) e grava um payload inicial derivado de
`<field>`, `<group>`, `<variable>` e dicas de `pattern` em textField. O CLI
também imprime entradas de inventário (ou devolve `{payload, inventory}` com
`--json`) para construções que precisam de porta manual: scriptlets, subreports,
gráficos, crosstabs, códigos de barras, imagens, parâmetros, consultas SQL,
expressões complexas e layout absoluto x/y/width/height.

```bash
isis-report migrate jrxml report.jrxml -o payload.json
isis-report migrate jrxml report.jrxml --json > migration-report.json
isis-report validate payload.json --json
```

O scanner é um ponto de partida, não um renderizador; valide e remodele o
payload com a checklist abaixo.

## Checklist de migração

Um playbook passo a passo para migrar um relatório de cada vez.

1. **Inventarie** todos os relatórios JRXML: fonte de dados, formatos de saída, agendamento, consumidores e se ainda são usados. Aposente relatórios mortos em vez de portá-los.
2. **Ordene**: comece por um relatório pequeno e somente leitura para aprender o mapeamento, e deixe os críticos de dinheiro para depois do primeiro sucesso.
3. **Capture dados de amostra** de cada relatório (linhas reais ofuscadas) em JSON ou CSV.
4. **Mapeie a forma**: bandas viram grupos/detalhes, parâmetros viram `meta`, variáveis viram campos `aggregate` (com `decimal: true` para dinheiro) e subreports viram `sections` extras.
5. **Porte os campos**: `pattern` vira `format_mask` literal (mais `rounding`), estilos condicionais viram `cell_rules`/`$row_rules`, larguras de coluna viram `width` e quebras de página por grupo viram `$page_break`.
6. **Porte os extras**: imagens como data URIs (seção `image`), gráficos (`chart`), crosstabs (`crosstab`) e códigos de barras (gere o data URI fora, ou `qr_code()` para QR).
7. **Compare lado a lado**: gere o PDF e compare com o PDF legado do Jasper usando
   `python scripts/compare_migration_pdfs.py legacy.pdf report.pdf --out .jev/jasper-migration`
   (páginas, similaridade de texto e similaridade de pixels/imagens opcional; veja
   [Verifique a migração](python-migration.md)).
8. **Valide conformidade** quando arquivar ou precisar de acessibilidade: rode o veraPDF contra os perfis PDF/A e PDF/UA que você alegar.
9. **Automatize** o novo relatório: CLI (ou `isis-report serve` durante a iteração), cron/timer do systemd ou a GitHub Action, e `sign_pdf` se o documento precisar de selo.
10. **Desative**: mantenha o JRXML original arquivado como somente leitura e remova o servidor Jasper, seus drivers e seu agendamento quando a nova saída for aceita.

```bash
isis-report init my-report                  # payload + template + README
isis-report serve my-report/payload.json --open --watch
isis-report generate my-report/payload.json -o report.pdf
isis-report inspect report.pdf --json
```
