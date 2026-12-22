# Architecture model

This page describes the **current architectural model** of `isis-report-lib` and
the planned refinement path. It complements [Standards](STANDARDS.md) (binding
rules) and [ADRs](adr/index.md) (accepted decisions).

## Context

`isis-report-lib` is a Python library (no server) that turns a report payload
into faithful outputs: PDF, HTML, XLSX, CSV, Markdown, JSON/JSONL, Parquet,
DOCX and plain text. The same payload can be consumed by the Python API, CLI,
MCP server and agent tooling.

```mermaid
flowchart LR
    User[Developer / Agent / CI] --> API[Python API]
    User --> CLI[CLI]
    User --> MCP[MCP server]
    API --> Core[Core pipeline]
    CLI --> API
    MCP --> API
    Core --> HTML[HTML/Jinja]
    Core --> Tabular[Tabular exports]
    Core --> PDF[PDF backends]
    HTML --> PDF
    PDF --> Post[PDF post-processing]
```

## Component model

| Component | Responsibility | Key modules |
|---|---|---|
| Public API | Stable sync/async entry points, payload normalization, convenience wrappers | `api.py`, `__init__.py`, `report.py` |
| Validation and preparation | Envelope validation, quotas, defaults, footer resolution, dataset/layout/meta preparation | `service.py`, `models.py`, `footer.py` |
| Layout engine | Pure data shaping: groups/details, aggregates, filters/order, footnotes, widths/rules | `layout/*`, `formatting.py` |
| Rendering | Jinja sandbox, template context, HTML/CSS composition | `rendering.py`, `templates/*`, `sanitize.py` |
| PDF engine | Browser pool, render options, backend selection, debug/artifact handling | `pdf.py`, `pdf_backends.py`, `pdf_options.py` |
| PDF processing | PDF/A-UA metadata, encryption, attachments, fonts, structure inspection | `pdf_processing/*`, `pdf_metadata.py` |
| Tabular exports | Shared table collection and format writers | `export.py`, `exporting/*` |
| Inputs/adapters | CSV/JSON/JSONL/Markdown/XML/Excel/Parquet/DB/DataFrame to payload | `inputs.py` |
| Integrations | CLI, MCP, skill text, completions/man | `cli.py`, `mcp.py`, `skills.py`, `completions.py` |
| Security utilities | Signing, logging redaction, media validation, quotas/errors | `signing.py`, `logging_utils.py`, `media.py`, `errors.py` |

## Runtime flows

### Report preparation (shared)

```mermaid
flowchart TD
    P[Payload] --> N[Normalize/validate envelope]
    N --> Q[Check quotas]
    Q --> D[Defaults/meta normalization]
    D --> L[Layout build or infer]
    L --> F[Resolve footer/footnotes/styles]
    F --> O[(dataset, layout, meta)]
```

`prepare_report(payload)` is the contract boundary for all outputs. A new output
must consume this tuple, not rebuild report semantics.

### Output flows

- **HTML/PDF**: `prepare_report` -> Jinja render -> optional PDF backend -> PDF
  post-processing (metadata/PDF-A-UA/encryption/attachments) when requested.
- **XLSX/CSV/Markdown/JSON/JSONL/Parquet/DOCX/text**: `prepare_report` ->
  `collect_tables` / section-aware writer -> format-specific serializer.
- **MCP/CLI**: parse request arguments -> call API/service helpers -> return text,
  JSON or base64 bytes. They must not duplicate business rules.

## Architectural boundaries

The codebase already follows the main boundary in `STANDARDS.md`:

- `layout/*`, `formatting.py`, charts/crosstab are pure and deterministic.
- `rendering` knows HTML/Jinja, not PDF post-processing.
- `pdf.py` owns browser lifecycle and egress guard.
- `exporting/*` owns output serialization, not rendering.
- `api.py` is a facade; `cli.py` and `mcp.py` are adapters.

Known pressure points (current):

- `service.py` concentrates preparation, validation summary, section assembly and
  PDF metadata/footer orchestration.
- `api.py` has repetitive wrappers because many formats share the same
  sync/async/toon pattern.
- `exporting/xlsx/writers.py` mixes workbook selection, native fallback
  capability checks, openpyxl rendering and print setup.
- Option validation is repeated across API/CLI/MCP for similar concepts.
- Capability negotiation with the native XLSX core is implicit in several checks.

## Target model (incremental)

The target is not a rewrite. It is a gradual extraction that keeps public
behavior stable.

```mermaid
flowchart TB
    Adapters[CLI / MCP / API wrappers] --> App[Application services]
    App --> Domain[Pure domain: layout/formatting/sections/footer rules]
    App --> Ports[Ports]
    Ports --> Render[HTML renderer]
    Ports --> Pdf[PDF backend/post-process]
    Ports --> Export[Tabular exporters]
    Ports --> Native[Native XLSX core]
```

### Refinement plan

1. **Document the model (this page)**
   - Keep `STANDARDS.md` as rules; keep this page as the component/flow map.
   - Add ADRs only for decisions that change boundaries or contracts.

2. **Slim service orchestration**
   - Extract validation-summary/report-summary helpers into a dedicated module
     (e.g. `validation.py`) while keeping `prepare_report` as the stable entry.
   - Keep section/table shaping pure and testable.

3. **Unify option contracts**
   - Centralize option schemas/normalizers for PDF/DOCX/XLSX/render options where
     API, CLI and MCP overlap.
   - Preserve field-aware errors (`PayloadError`/`ExportError` paths).

4. **Modularize XLSX export**
   - Separate workbook planning, openpyxl writer, native capability adapter and
     print-setup/footer application.
   - Make native fallback decisions explicit and testable.

5. **Capability-driven native core**
   - Keep a small capability object (`supports_workbook_properties`,
     `supports_print_footer`, etc.) used by one adapter.
   - Fall back to openpyxl when a required capability is missing.

6. **Adapter thinness**
   - CLI/MCP should map arguments to application calls; no format-specific
     business rules beyond transport concerns.

## Guardrails

- No new runtime dependency without an ADR/roadmap decision.
- No behavior change without tests for the affected format.
- No duplicated validation rule in a second adapter without a shared helper.
- No breaking public API; deprecations follow `SUPPORT.md`.
- Keep `prepare_report(dataset, layout, meta)` as the compatibility contract.
