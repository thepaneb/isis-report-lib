# Hub de migração

Guias e helpers para migrar uma stack de relatórios existente para o
`isis-report-lib`. Escolha a ferramenta de origem, porte primeiro um relatório
pequeno, valide o payload e compare a saída antes de aposentar a ferramenta
antiga.

## Escolha a origem

| Origem | Guia | Helper |
| --- | --- | --- |
| JasperReports (`.jrxml`) | [Migração do JasperReports](jasper-migration.md) | `isis-report migrate jrxml report.jrxml -o payload.json` (payload inicial + inventário) |
| ReportLab | [Migração de bibliotecas Python](python-migration.md) | exemplos antes/depois e helper de comparação de PDFs |
| WeasyPrint | [Migração de bibliotecas Python](python-migration.md) | mantenha o HTML/CSS como template Jinja customizado se precisar; helper de comparação de PDFs |
| fpdf2 | [Migração de bibliotecas Python](python-migration.md) | exemplos antes/depois e helper de comparação de PDFs |
| pandas Styler / Great Tables | [Livro de receitas](how-to/cookbook.md) | mapeamento de payload para formatos, barras, gradientes, regras, tooltips, notas de rodapé, spanners e valores ausentes |
| Porta Rust | [Migrating from the Python library](https://github.com/thepaneb/rust-isis-report-lib/blob/main/docs/migration-python.md) | contrato de payload compartilhado e mapa de entry points |

## Fluxo comum

1. **Inventarie** cada relatório: entradas, saídas, agenda, consumidores e se
   ainda é usado. Aposente relatórios mortos em vez de portá-los.
2. **Guarde uma linha de base**: capture dados de exemplo anonimizados como JSON
   ou CSV e mantenha um PDF legado por relatório para comparação.
3. **Porte um payload**: use o scanner inicial para JRXML ou os mapas de
   conceitos do guia de migração Python. Valide com
   `isis-report validate payload.json --json` ou `validate_payload_summary`
   (veja a receita de [gate de validação em CI](how-to/cookbook.md#ci-validation-gate)).
4. **Gere as saídas** a partir do mesmo payload: PDF, HTML, XLSX, CSV,
   Markdown, JSON/JSONL, Parquet, DOCX ou texto puro.
5. **Compare PDFs**: use o helper de comparação de migração para qualquer PDF
   legado:

   ```bash
   python scripts/compare_migration_pdfs.py legacy.pdf report.pdf --out .jev/migration
   ```

   Ele sempre informa contagens de páginas e similaridade de texto (via
   `pypdf`), e com PyMuPDF e Pillow instalados também calcula similaridade de
   pixels e salva imagens lado a lado/diff por página mais
   `migration-report.md`. Use `isis-report diff` para comparações entre duas
   saídas de payload do isis-report.
6. **Valide a conformidade** quando necessário: rode veraPDF nos perfis PDF/A ou
   PDF/UA que você alega, inspecione PDFs com `isis-report inspect` e
   `isis-report structure`, e teste criptografia ou assinatura. Para notas
   híbridas Factur-X/ZUGFeRD, embuta o XML CII carregado pela aplicação com
   `FacturX` ou `--factur-x` (PDF/A-3b, anexo `/Data` e schema de extensão XMP FX)
   e valide o XML com ferramentas externas de Factur-X além do PDF com veraPDF;
   veja a receita de
   [nota híbrida Factur-X](how-to/cookbook.md#factur-x-hybrid-invoice).
7. **Automatize e desative**: migre a agenda para o CLI, GitHub Action ou imagem
   Docker, arquive o projeto antigo como somente leitura e remova seu runtime
   quando a nova saída for aceita.

## Relacionados

- [Comparação](comparison.md) - matriz honesta contra WeasyPrint, ReportLab e
  fpdf2.
- [Toolbox](toolbox.md) - todas as superfícies executáveis, incluindo `migrate`
  e o helper de comparação.
- [Livro de receitas](how-to/cookbook.md) - payloads para copiar e colar,
  incluindo um [gate de validação em CI](how-to/cookbook.md#ci-validation-gate)
  e uma [nota híbrida Factur-X](how-to/cookbook.md#factur-x-hybrid-invoice).
- [Solução de problemas](how-to/troubleshooting.md) - erros comuns e correções.
- [Galeria](gallery.md) - saídas reais dos payloads de exemplo.
