# Modelo arquitetural

Esta página descreve o **modelo arquitetural atual** da `isis-report-lib` e o
caminho de refinamento planejado. Ela complementa [Standards](https://thepaneb.github.io/isis-report-lib/STANDARDS/)
(regras obrigatórias, em inglês) e os ADRs.

## Contexto

A `isis-report-lib` é uma biblioteca Python (sem servidor) que transforma um
payload de relatório em saídas fiéis: PDF, HTML, XLSX, CSV, Markdown,
JSON/JSONL, Parquet, DOCX e texto puro. O mesmo payload pode ser consumido pela
API Python, CLI, servidor MCP e tooling de agentes.

```mermaid
flowchart LR
    User[Desenvolvedor / Agente / CI] --> API[API Python]
    User --> CLI[CLI]
    User --> MCP[Servidor MCP]
    API --> Core[Pipeline central]
    CLI --> API
    MCP --> API
    Core --> HTML[HTML/Jinja]
    Core --> Tabular[Exportações tabulares]
    Core --> PDF[Backends PDF]
    HTML --> PDF
    PDF --> Post[Pós-processamento PDF]
```

## Modelo de componentes

| Componente | Responsabilidade | Módulos principais |
|---|---|---|
| API pública | Entradas sync/async estáveis, normalização de payload, wrappers de conveniência | `api.py`, `__init__.py`, `report.py` |
| Validação e preparação | Validação do envelope, quotas, defaults, resolução de rodapé, preparação de dataset/layout/meta | `service.py`, `models.py`, `footer.py` |
| Motor de layout | Modelagem pura: grupos/detalhes, agregações, filtros/ordem, notas, larguras/regras | `layout/*`, `formatting.py` |
| Renderização | Sandbox Jinja, contexto de template, composição HTML/CSS | `rendering.py`, `templates/*`, `sanitize.py` |
| Motor PDF | Pool do browser, opções de render, seleção de backend, debug/artefatos | `pdf.py`, `pdf_backends.py`, `pdf_options.py` |
| Processamento PDF | Metadados PDF/A-UA, criptografia, anexos, fontes, inspeção de estrutura | `pdf_processing/*`, `pdf_metadata.py` |
| Exportações tabulares | Coleta compartilhada de tabelas e writers por formato | `export.py`, `exporting/*` |
| Entradas/adaptadores | CSV/JSON/JSONL/Markdown/XML/Excel/Parquet/DB/DataFrame para payload | `inputs.py` |
| Integrações | CLI, MCP, texto da skill, completions/man | `cli.py`, `mcp.py`, `skills.py`, `completions.py` |
| Utilitários de segurança | Assinatura, redação de logs, validação de mídia, quotas/erros | `signing.py`, `logging_utils.py`, `media.py`, `errors.py` |

## Fluxos

### Preparação compartilhada

```mermaid
flowchart TD
    P[Payload] --> N[Normalizar/validar envelope]
    N --> Q[Checar quotas]
    Q --> D[Defaults/normalização de meta]
    D --> L[Construir ou inferir layout]
    L --> F[Resolver rodapé/notas/estilos]
    F --> O[(dataset, layout, meta)]
```

`prepare_report(payload)` é o contrato compartilhado de todas as saídas. Uma
nova saída deve consumir essa tupla, não reconstruir semântica do relatório.

### Fluxos por saída

- **HTML/PDF**: `prepare_report` -> render Jinja -> backend PDF opcional ->
  pós-processamento PDF quando solicitado.
- **XLSX/CSV/Markdown/JSON/JSONL/Parquet/DOCX/texto**: `prepare_report` ->
  `collect_tables` / writer por seção -> serializador do formato.
- **MCP/CLI**: parse de argumentos -> chamada da API/serviço -> retorno de
  texto, JSON ou bytes em base64. Não devem duplicar regras de negócio.

## Fronteiras arquiteturais

O código já segue a fronteira principal do `STANDARDS.md`:

- `layout/*`, `formatting.py`, charts/crosstab são puros e determinísticos.
- `rendering` conhece HTML/Jinja, não pós-processamento PDF.
- `pdf.py` é dono do ciclo de vida do browser e da guarda de egress.
- `exporting/*` é dono da serialização, não da renderização.
- `api.py` é fachada; `cli.py` e `mcp.py` são adaptadores.

Pontos de pressão atuais:

- `service.py` concentra preparação, resumo de validação, montagem de seções e
  orquestração de metadados/rodapé PDF.
- `api.py` tem wrappers repetitivos pelo padrão sync/async/toon.
- `exporting/xlsx/writers.py` mistura seleção de workbook, fallback nativo,
  renderização openpyxl e print setup.
- Validação de opções se repete entre API/CLI/MCP.
- A negociação de capacidades do core XLSX nativo está espalhada.

## Modelo alvo (incremental)

O alvo não é reescrita. É extração gradual mantendo comportamento público.

```mermaid
flowchart TB
    Adapters[CLI / MCP / wrappers da API] --> App[Serviços de aplicação]
    App --> Domain[Domínio puro: layout/formatação/seções/rodapé]
    App --> Ports[Portas]
    Ports --> Render[Renderer HTML]
    Ports --> Pdf[Backend/pós-processamento PDF]
    Ports --> Export[Exportadores tabulares]
    Ports --> Native[Core XLSX nativo]
```

### Plano de refinamento

1. **Documentar o modelo (esta página)**
   - Manter `STANDARDS.md` como regras; manter esta página como mapa de
     componentes/fluxos.
   - Criar ADR apenas quando uma fronteira/contrato mudar.

2. **Enxugar a orquestração do service**
   - Extrair resumo de validação/projeto para módulo dedicado (ex.:
     `validation.py`), mantendo `prepare_report` estável.
   - Manter modelagem de seções/tabelas pura e testável.

3. **Unificar contratos de opções**
   - Centralizar normalização de opções PDF/DOCX/XLSX/render onde API, CLI e
     MCP se sobrepõem.
   - Preservar erros com campo (`PayloadError`/`ExportError`).

4. **Modularizar exportação XLSX**
   - Separar planejamento do workbook, writer openpyxl, adaptador de capacidade
     nativa e aplicação de print setup/rodapé.
   - Tornar decisões de fallback nativo explícitas e testáveis.

5. **Core nativo orientado a capacidades**
   - Manter objeto de capacidades pequeno (`supports_workbook_properties`,
     `supports_print_footer` etc.) usado por um adaptador.
   - Cair para openpyxl quando a capacidade necessária faltar.

6. **Adaptadores finos**
   - CLI/MCP devem mapear argumentos para chamadas de aplicação; sem regra de
     negócio de formato além do transporte.

## Guardrails

- Sem nova dependência de runtime sem ADR/decisão no roadmap.
- Sem mudança de comportamento sem teste do formato afetado.
- Sem regra de validação duplicada em segundo adaptador sem helper compartilhado.
- Sem quebra de API pública; depreciações seguem `SUPPORT.md`.
- Manter `prepare_report(dataset, layout, meta)` como contrato de compatibilidade.
