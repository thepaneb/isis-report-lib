# Moldando o relatório

Omita `layout` para inferir as colunas a partir dos dados. Aninhe uma lista sob
uma chave e cada pai vira um grupo com sua própria tabela de detalhe (várias
listas de detalhe por item são permitidas); aninhamento mais profundo vira
seções:

```python
payload = {
    "meta": {"title": "By company"},
    "layout": {"company": {"label": "Company", "format_mask": "str", "alignment": "left"}},
    "data": [{"company": "ACME", "orders": [{"order": 1}, {"order": 2}]}],
}
```

O comportamento é declarativo, não posicional — o documento se adapta aos dados:

- `meta.page` (`size`, `orientation`, `margins`) define a página do PDF; um `pdf_options` explícito vence.
- `meta.footer` (ou `layout.$footer` em payloads tabulares) adiciona conteúdo de rodapé: uma string ou `{"text": "...", "field": "..."}`. `text` mantém quebras de linha como linhas separadas; o campo opcional é lido do primeiro registro e formatado com `format_mask`/`timezone`/`rounding`/`substitutions`/`missing_text` do layout (`{value}` ou `{field_name}` em `text` é substituído; sem placeholder, o valor é anexado); um objeto de campo pode sobrescrever essas opções. O PDF renderiza em todas as páginas (com a linha padrão de data/página/marca); o DOCX grava as mesmas linhas resolvidas nos rodapés das seções e o XLSX grava no rodapé de impressão (sem marcação/paginação do PDF). Sem a chave, o rodapé existente fica inalterado; `pdf_options.footer_template` explícito ainda vence e PDF/UA desativa o rodapé.
- `meta.direction` aceita `"ltr"` (padrão) ou `"rtl"`; define a direção do documento e mapeia o alinhamento lógico esquerda/direita em tabelas, crosstabs e imagens.
- `pdf_options` também aceita `print_background` (padrão true), `scale` (0.1–2), `page_ranges`, `width`/`height` (ambos, sobrepondo `format`) e `timeout` em milissegundos; veja a tabela do README.
- `pdf_options={"pdf_ua": True}` grava marcadores de catálogo e XMP de PDF/UA-1 (somente Chromium) e desativa header/footer; `metadata` sobrescreve `title`/`author`/`subject`/`keywords`/`language`/`creator`. `pdf_ua2=True` grava o marcador PDF/UA-2 (PDF 2.0) e repara a árvore de estrutura; combina com PDF/A-4. Use `audit_pdf_fonts(pdf_bytes)` para conferir se as fontes estão embutidas; PDFs criptografados aceitam `password=` ou `decrypt_pdf(pdf_bytes, password)`. `verify_pdf` lê PDFs criptografados sem a senha (o selo é anexado em texto claro). Isso não é uma certificação; valide com veraPDF.
- `pdf_a="1a"`/`"1b"`/`"2a"`/`"2b"`/`"2u"`/`"3a"`/`"3b"`/`"3u"`/`"4"`/`"4e"`/`"4f"` adiciona o output intent ICC sRGB e XMP `pdfaid`; `attachments=[{"name": ..., "data": b"...", "mime_type": ...}]` embute arquivos. PDF/A-3 e 4e aceitam anexos, PDF/A-1 e 2 rejeitam, e PDF/A-4f (PDF 2.0) exige pelo menos um; PDF/A-4 base rejeita anexos arbitrários (os arquivos embutidos precisam ser PDF/A). PDF/A-1 é PDF 1.4 com streams CIDSet e sem dicionário Info; PDF/A-1 rejeita transparência e JPEG 2000 com erro acionável; todas as variantes PDF/A-4 omitem o Info e combinam com PDF/UA-2, não com PDF/UA-1. Valide com veraPDF.
- `pdf_options={"factur_x": FacturX(xml, level="en16931")}` (um mapeamento, string XML, `PdfProfile().with_factur_x(...)` ou CLI `--factur-x FILE --factur-x-level LEVEL`) embute um XML CII Factur-X/ZUGFeRD fornecido pela aplicação como `factur-x.xml` (`/Data`) em PDF/A-3b com o schema de extensão XMP `fx`. `pdf_a` deve ser omitido ou `"3b"`; criptografia e outros perfis PDF/A são rejeitados, assim como XML vazio, grande demais (> 8 MiB) ou com `DOCTYPE`/`ENTITY`. Os níveis são `minimum`, `basic-wl`, `basic`, `en16931` (padrão) e `extended`. A biblioteca não gera nem valida o esquema do XML CII: a aplicação é dona do XML e deve validá-lo com ferramentas externas de Factur-X; os marcadores PDF/A-3b não são certificação (valide com veraPDF).
- `encryption={"user_password": ..., "owner_password": ..., "permissions": {...}}` usa AES-256; as senhas vêm só de `pdf_options` e nunca são logadas. Use um `owner_password` distinto quando as permissões importarem; não combina com PDF/A/PDF/UA, e assine depois de gerar os bytes criptografados.
- `list_pdf_attachments(pdf_bytes, password=...)` / `extract_pdf_attachment(pdf_bytes, name, password=...)` leem arquivos embutidos; o CLI expõe isso em `isis-report inspect` (senha via `--password-env`, nunca no argv). `inspect_pdf_security(pdf_bytes, password=...)` informa a cifra, V/R, tamanho da chave, criptografia dos metadados e permissões. `isis-report generate` expõe essas opções de PDF como `--pdf-a`, `--pdf-ua`, `--pdf-ua-2`, `--author`/`--subject`/`--keywords`, `--attach`, `--user-password-env`/`--owner-password-env`/`--permissions` e `--reproducible`; as senhas de criptografia vêm apenas das variáveis de ambiente nomeadas e nunca são logadas. `write_csv(payload, stream)` / `write_xlsx(payload, stream)` escrevem as saídas em um objeto file-like; com 1M linhas o pico do CSV cai de 52 MiB para 0,3 MiB.
- `generate_xlsx(payload, xlsx_options={"excel_table": True})` envolve cada tabela de dados em uma tabela do Excel (ListObject com filtro e referência estruturada próprios); isso desativa o caminho nativo rápido.
- `aggregate` (`sum|count|avg|min|max|median|distinct`) adiciona rodapés de grupo, `tfoot` de detalhe e um resumo geral.
- `$print_when` mantém apenas as linhas que casam; `$order_by` as ordena (nulos por último); `$page_break: "before"|"after"` inicia uma nova página por grupo; `$caption` dá título a uma lista de detalhe; `$row_rules` estiliza a linha inteira (`[{field, equals, background}]`).
- `visible` / `visible_when` escondem colunas; `cell_rules` colorem células por valor (o primeiro match vence) e aceitam `max`/`min`/`above_average` relativos à coluna.
- `missing_text` nomeia `None` explicitamente; `substitutions` mapeiam valores brutos antes da formatação.
- `footnote` (`"text"` ou `{"mark", "text"}`) anota o rótulo de uma coluna; as notas saem por relatório/seção, na aba `Notes` do XLSX e como linhas `# [mark]` no CSV.
- `color_scale: {min, max}` cria gradientes e `data_bar: true` barras na célula (HTML/PDF) e nativas do Excel (XLSX) para visualizar magnitude; `meta.summary_side` move o resumo geral.
- `meta.style` define cor, fundo, negrito e itálico por local do documento: `header`, `title`, `subtitle` e `summary` (HTML, XLSX e DOCX); o DOCX também aplica a cor de marca de `meta.theme`/`meta.accent_color` a títulos e cabeçalhos de tabela, repete a linha de cabeçalho e mapeia `width` do campo para colunas do Word (`%` da largura útil, `ch` como 0,1 pol. por caractere).
- Campo `markdown: true` renderiza um subset seguro de Markdown (`**negrito**`, `*itálico*`, `` `código` ``) em HTML/PDF; o texto é escapado antes e CSV/XLSX mantêm o texto puro.
- `xlsx_options={"totals_formula": True}` grava fórmulas `SUBTOTAL` vivas nas linhas de total, e o campo `validation: {type: "list"|"number", ...}` adiciona validação de dados do Excel à coluna. `xlsx_options={"reproducible": True}` fixa os timestamps do zip e as datas do documento para saída byte-estável; `{"merge_title": True}` mescla o título/subtítulo pelas colunas (usa o writer random-access); `{"native_sparklines": True}` grava sparklines reais do Excel para colunas `sparkline` (os números vão para colunas auxiliares ocultas).
- `pdf_options={"reproducible": True}` normaliza os timestamps do PDF/XMP e deriva um `/ID` estável no trailer (defina um `meta.printed_at` fixo; incompatível com criptografia).
- Prefere builders? `PdfProfile().with_pdf_a("2b").with_metadata(PdfMetadata().with_title("T")).to_dict()` produz o mesmo dict de `pdf_options` (`PdfPermissions`/`PdfEncryption` encadeiam junto).
- Para pré-visualizar enquanto edita: `isis-report serve payload.toon --open` sobe um servidor local (127.0.0.1) que re-renderiza o HTML a cada reload; adicione `--watch` para a página recarregar sozinha quando o payload ou os templates mudarem.
- Projeto novo? `isis-report init my-report` cria `payload.json`, `templates/report.jinja` e um `README.md` prontos para rodar.
- Máscaras próprias: `register_mask("stars", lambda value, field: "★" * int(value))` (ou um entry point `isis_report_lib.masks`); `available_masks()` lista as disponíveis.
- Tema (brand kit): `meta.theme: "forest"` (ou `mono`, `sunset`, `ocean`, `slate`, `midnight`, `default`) ou um objeto `{brand_color, strips, header_contrast, font}` combinado sobre os tokens `default`; `meta.accent_color` continua tendo prioridade sobre a cor da marca.
- Marca d'água e mídia: `Watermark("DRAFT").with_opacity(0.1).to_dict()` e `Media.image(png_bytes)` (data URI; validado no uso).
- Tooltips de célula: campo `tooltip: "texto"` (estático) ou `tooltip_field: "<outro campo>"` adiciona um atributo `title` no HTML.
- Imagens em células: campo `image: true` renderiza um valor data-URI de imagem como `<img>` em HTML/PDF (o gate de mídia valida); CSV/XLSX mantêm o rótulo da coluna.
- Campo `spanner: "Grupo"` coloca colunas consecutivas sob um rótulo de cabeçalho compartilhado (cabeçalho multi-nível) em HTML/PDF e XLSX.
- Campo `width: "12ch"` (ou um número percentual) define a largura da coluna: HTML usa `colgroup`, XLSX mapeia `ch` exatamente e escala `%`, DOCX mapeia `%` para a largura útil da página e `ch` para 0,1 pol. por caractere (unidades físicas diretamente).
- Campos de header/footer de grupo são renderizados por nome (uma chave ausente não descarta outro campo); `hide_if_missing: true` omite o campo quando o registro não tem essa chave.
- `format_mask` também aceita padrões literais do Babel (`#,##0.00`, `MM/yy`, só hora `HH:mm`/`HH:mm:ss` ou data/hora combinados) e `rounding` sobrescreve o arredondamento Decimal (`half_even` por padrão, `half_up`, ...). As máscaras embutidas `time` e `datetime` formatam objetos `time`/`datetime` com Babel/CLDR; o campo `timezone` (nome IANA via `zoneinfo` da stdlib) converte valores datetime (datetimes com fuso mantêm o offset a menos que sobrescrito; datetimes ingênuos são tratados como UTC ao converter). `decimal: true` faz `sum`/`avg` e `running_balance` acumularem com `Decimal`.

Veja a tabela de parâmetros do README para a lista exaustiva.
