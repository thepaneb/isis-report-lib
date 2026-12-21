# Skill de agente

A biblioteca traz uma **Agent Skill** (`SKILL.md`, o formato usado por
assistentes de código) que ensina a um agente como usá-la: o contrato do
payload, máscaras e parâmetros, opções de PDF, regras de segurança e as
armadilhas comuns.

```bash
isis-report skill            # imprime (pode ser canalizado para o agente)
isis-report skill -o SKILL.md
```

```python
from isis_report_lib import agent_skill

text = agent_skill()
```

Ela fica no wheel em `isis_report_lib/assets/skills/isis-report/SKILL.md`, então
um pacote instalado sempre carrega a versão correspondente ao código.

## O que cobre

- Quickstart e a fachada `Report`.
- `meta` / `layout` / `sections` / `data`.
- Máscaras (incluindo `time`/`datetime` e `timezone` no campo), agregados e parâmetros de relatório.
- Templates e as macros de `components.jinja` (`cover`, `kpi_grid`,
  `signature_block`, `disclaimer`).
- Opções de PDF (PDF/A, PDF/UA, anexos, criptografia, metadados,
  reproduzível e notas híbridas Factur-X/ZUGFeRD), conteúdo de rodapé
  (`meta.footer` ou `layout.$footer` com texto estático multilinha e campo
  opcional do primeiro registro formatado; páginas PDF e rodapés de seção no
  DOCX), e as flags do
  `isis-report generate` (`--pdf-a`, `--pdf-ua-2`, `--attach`, criptografia só
  via ambiente e `--reproducible`).
- Validação consolidada (`validate_payload`, `validate_project_summary`, CLI
  `validate --json`), `lint_template`, `migrate jrxml`, `diff`/`diff_payloads`
  e inspeção da árvore de estrutura do PDF.
- Geração de QR por `qr_code`, `isis-report qr`/`barcode` e MCP `qr_code`
  (extra opcional `[barcode]`/segno).
- Entradas de payload do CLI em `generate`/`render`/`serve`/`diff`/`validate`:
  JSON, JSONL, TOON, CSV, Markdown, Excel (`.xlsx`/`.xlsm` + `--sheet`),
  Parquet e XML, com sobrescrita por `--input-format` e descoberta em
  lote/diretório.
- Exportações binárias MCP (`export_xlsx`, `export_docx` com o extra `[docx]`
  opcional, `write_parquet`) retornam JSON em base64 com dica de instalação.
- Renderização MCP com template customizado: `render_html` aceita
  `template_dir`/`template_name` locais confiáveis, `inline_css` e
  `interactive` com erros de opção com campo, e o prompt `render_report`
  menciona essas opções.
- Opções de DOCX (`docx_options={"reproducible": True}`), wrappers async
  `agenerate_docx`/`agenerate_docx_from_toon`, estilo `meta.style`/tema,
  cabeçalhos de tabela repetidos e larguras de coluna.
- Regras de segurança (dados não confiáveis, sem caminhos/URLs/senhas em
  payloads, quotas).
- Armadilhas (dados crus sem layout, limites do WeasyPrint, Factur-X PDF/A-3b,
  assinar depois de criptografar).

A skill embutida aponta para as receitas do livro de receitas de um
[gate de validação em CI](how-to/cookbook.md#ci-validation-gate) e de uma
[nota híbrida Factur-X](how-to/cookbook.md#factur-x-hybrid-invoice).
