# Paridade entre formatos de saída

Esta matriz resume o que o **mesmo payload** produz em cada formato de saída.
É um guia de referência/produto, não um contrato de conformidade: quando a
célula diz *Parcial*, leia a nota.

Legenda: **Sim** suportado, **Parcial** suportado com limites, **Não** não
suportado, **N/A** não se aplica.

## Formatos

| Formato | API / CLI principal | Precisa de browser | Uso típico |
|---|---|---:|---|
| HTML | `render_html` / `isis-report render` | Não | Preview, base para e-mail/template, embedding |
| PDF | `generate_pdf` / `isis-report generate --format pdf` | Sim (padrão Playwright/Chromium) | Impressão/arquivo/distribuição |
| XLSX | `generate_xlsx` / `--format xlsx` | Não | Análise/edição em planilha |
| CSV | `generate_csv` / `--format csv` | Não | Intercâmbio/importação de dados |
| Markdown | `generate_markdown` / `--format markdown` | Não | Docs, PRs, fluxos em texto |
| JSON | `generate_json` / `--format json` | Não | Consumo por máquina |
| JSONL | `generate_jsonl` / `--format jsonl` | Não | Ingestão streaming/linha a linha |
| DOCX | `generate_docx` / `--format docx` | Não | Entrega de documento editável |
| Text | `render_text` / `--format text` | Não | LLM/RAG/indexação em texto |
| Parquet | `write_parquet` / `--format parquet` | Não | Intercâmbio analítico colunar |

## Conteúdo e layout

| Capacidade | HTML | PDF | XLSX | CSV | Markdown | JSON | JSONL | DOCX | Text | Parquet |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Linhas/colunas tabulares | Sim | Sim | Sim | Sim | Sim | Sim | Sim | Sim | Sim | Sim |
| Grupos hierárquicos/tabelas de detalhe | Sim | Sim | Sim | Parcial | Parcial | Sim | Sim | Parcial | Parcial | Parcial |
| Agregados / resumo | Sim | Sim | Sim | Sim | Sim | Sim | Sim | Sim | Sim | Parcial |
| Formatação/locale de valores | Sim | Sim | Parcial | Sim | Sim | Parcial | Parcial | Parcial | Sim | Parcial |
| `missing_text` / substituições | Sim | Sim | Sim | Sim | Sim | Parcial | Parcial | Sim | Sim | Parcial |
| Regras condicionais de célula/linha | Sim | Sim | Parcial | Não | Não | Não | Não | Parcial | Não | Não |
| Escala de cor / data bars | Sim | Sim | Parcial | Não | Não | Não | Não | Não | Não | Não |
| Imagens (data URI) | Sim | Sim | Não | Não | Não | Não | Não | Parcial | Não | Não |
| Notas de rodapé / notas de origem | Sim | Sim | Sim | Sim | Sim | Parcial | Parcial | Sim | Sim | Não |
| Markdown em células (`markdown: true`) | Sim | Sim | Não | Não | Não | Não | Não | Parcial | Parcial | Não |

Notas:
- *Parcial* em exports hierárquicos significa que o conteúdo é achatado/representado como tabelas/registros, não como a hierarquia visual original.
- JSON/JSONL preservam valores estruturados; strings formatadas para exibição são específicas do formato.
- XLSX suporta estilo/fórmulas/data bars em caminhos suportados; nem todo efeito visual do HTML tem equivalente em planilha.

## Seções e conteúdo rico

| Capacidade | HTML | PDF | XLSX | CSV | Markdown | JSON | JSONL | DOCX | Text | Parquet |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Seções compostas (`table/text/kpi/chart/crosstab/image/toc/html`) | Sim | Sim | Parcial | Parcial | Parcial | Sim | Sim | Parcial | Parcial | Parcial |
| Gráficos (SVG em HTML/PDF) | Sim | Sim | Parcial | Não | Não | Parcial | Parcial | Parcial | Não | Não |
| Gráficos nativos no Excel | N/A | N/A | Parcial | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| TOC / bookmarks | Sim | Sim | Não | Não | Não | Não | Não | Parcial | Não | Não |
| Marca d'água | Sim | Sim | Não | Não | Não | Não | Não | Não | Não | Não |

Notas:
- *Parcial* para seções em formatos não-PDF significa que os dados da seção são exportados na forma adequada ao formato (tabelas/linhas/texto), não como documento composto paginado.
- Gráficos nativos no Excel dependem do tipo/capacidade (`openpyxl`/caminho nativo).

## Recursos de documento/segurança

| Capacidade | HTML | PDF | XLSX | CSV | Markdown | JSON | JSONL | DOCX | Text | Parquet |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Tamanho/orientação/margens de página | N/A | Sim | Parcial | N/A | N/A | N/A | N/A | Parcial | N/A | N/A |
| Configuração de impressão (repetir cabeçalho/ajuste/paisagem) | N/A | Parcial | Sim | N/A | N/A | N/A | N/A | Parcial | N/A | N/A |
| Bookmarks / outline | Parcial | Sim | Não | Não | Não | Não | Não | Parcial | Não | Não |
| Metadados PDF / PDF/A / PDF/UA | N/A | Sim | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Assinatura / criptografia | N/A | Sim | Não | Não | Não | Não | Não | Não | Não | Não |
| Política de hosts/recursos permitidos | Sim | Sim | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Proteção contra injeção de fórmula | N/A | N/A | Sim | Sim | N/A | N/A | N/A | Parcial | N/A | N/A |

## Notas por formato

| Área | Notas |
|---|---|
| PDF/HTML | Saídas visuais de referência. HTML é sanitizado; PDF usa o mesmo relatório renderizado com recursos de página/impressão. |
| XLSX | Saída orientada a dados. Suporta estrutura de tabela, resumos, formatos numéricos/data, proteção contra injeção de fórmula e recursos visuais selecionados (ex.: data bars/estilos/configuração de impressão) quando implementados. Gráficos nativos dependem do tipo/capacidade. |
| CSV | Saída plana de intercâmbio com cabeçalho/linhas e proteção contra injeção de fórmula. Sem estilo, imagens, gráficos ou layout visual composto. |
| Markdown | Tabelas/seções legíveis em texto. Sem estilo ou semântica de layout rico/executável. |
| JSON/JSONL | Saídas estruturadas para máquina. Preservam melhor a estrutura do resultado/payload; JSONL é linha a linha para streaming/ingestão. |
| DOCX | Saída em documento editável. Suporta o conteúdo do relatório em formato de documento; paridade visual com HTML/PDF é parcial. |
| Text | Projeção de texto visível sanitizado para LLM/RAG/busca. Sem semântica de layout/estilo/mídia. |
| Parquet | Exportação colunar para analytics. Sem semântica visual/de layout de relatório. |

## Como usar esta matriz

- Trate **PDF/HTML** como saídas de referência visual.
- Trate **XLSX/CSV/JSON/JSONL/Parquet** como saídas de intercâmbio de dados.
- Trate **Text** como projeção para LLM/RAG (conteúdo visível, sanitizado).
- Ao adicionar uma feature, defina seu comportamento para cada formato alvo ou marque explicitamente como não suportado.
