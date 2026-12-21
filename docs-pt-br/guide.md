# Guias práticos

Guias orientados a tarefas para o dia a dia com o isis-report-lib. Cada guia
é independente e cobre um trabalho; o
[README](https://github.com/thepaneb/isis-report-lib#readme) continua sendo a
referência exaustiva (todas as tabelas de parâmetros ficam lá). Novo na
biblioteca? Comece pelo [tutorial do primeiro relatório](tutorials/first-report.md)
ou pelo [guia rápido](quickstart.md).

## Dados e layout

- [Carregando dados](how-to/loading-data.md) - JSON, JSONL, CSV, `.toon`, XML,
  Markdown, Parquet, dataframes, DuckDB e DB-API.
- [Moldando o relatório](how-to/shaping-report.md) - grupos aninhados,
  agregações, ordenação, visibilidade, estilos, temas, máscaras e opções de
  coluna.

## Receitas

- [Livro de receitas](how-to/cookbook.md) - payloads para copiar e colar nos
  formatos mais comuns: decimais, saldo corrente, filtros, destaques, temas,
  crosstab, extras do Excel, arquivos PDF/A e comandos em lote.

## Saída e PDF

- [Depurando um PDF](how-to/debugging-pdf.md) - dumps de HTML/PNG/trace via
  `debug_dir`.
- [Backends de PDF](how-to/pdf-backends.md) - Chromium (padrão) e o backend
  experimental WeasyPrint.
- [Documentos compostos](how-to/composed-documents.md) - seções, gráficos, KPIs,
  crosstabs, imagens, marcas d'água e sumário.
- [Texto para IA/RAG](how-to/text-exports.md) - texto puro, Markdown, JSON, JSONL,
  Parquet, DOCX e a fachada `Report`.
- [Assinatura de relatórios](how-to/signing-reports.md) - selo HMAC, rotação de
  chaves e permissões.
- [Templates e componentes customizados](how-to/custom-templates.md) -
  `template_dir` e as macros incluídas.

## Operação e segurança

- [Protegendo entrada não confiável](how-to/hardening-input.md) - quotas do
  operador e allow-list de hosts de saída.
- [Receitas de CLI](how-to/cli-recipes.md) - invocações comuns do `isis-report`.
- [CI e Docker](how-to/ci-docker.md) - a GitHub Action e a imagem Docker.
- [Solução de problemas](how-to/troubleshooting.md) - erros comuns e correções.
- [Hub de migração](migration.md) - visão geral de cada caminho, guia e helper de migração.
- [Migração do JasperReports](jasper-migration.md) - portando um relatório Jasper.
- [Migração de bibliotecas Python](python-migration.md) - saindo de ReportLab, WeasyPrint ou fpdf2, com o helper de comparação de PDFs.
- [Skill de agente](agent-skill.md) - o `SKILL.md` incluído para agentes de código.
- [Servidor MCP](how-to/mcp.md) - servidor JSON-RPC via stdio (`isis-report mcp` / `isis-report-mcp`) para clientes de agente.

## Contexto

- [Core nativo do XLSX](explanation/native-xlsx-core.md) - como o core Rust
  opcional acelera o XLSX e quando o openpyxl é usado.
