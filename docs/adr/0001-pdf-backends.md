# ADR-0001: PDF backends - Chromium default, WeasyPrint experiment

- **Status:** Accepted
- **Date:** 2026-11-30
- **Related:** [ADR-0003](0003-playwright-pdf.md), [comparison](../comparison.md), [roadmap](../ROADMAP.md)

## Context

The PDF path renders HTML with Chromium through Playwright. The `[pdf]` extra
(planned for 1.0) removes Playwright from the core install, but users who want
PDF still need a browser. A second backend could offer a no-browser option, but
WeasyPrint has its own costs:

- system libraries (Pango, Cairo, GDK-PixBuf) and a second packaging/support
  matrix on Windows and macOS;
- weaker CSS/SVG coverage than Chromium;
- tagged PDF and outline support arrived later (WeasyPrint 66+) and is narrower
  than Chromium's, so accessibility parity needs verification;
- URL fetching and font loading are a fresh egress/security surface.

The project's comparison page promises an honest trade-off matrix, not a
feature-count race.

## Decision

- **Chromium via Playwright remains the default and reference backend.** It is
  the backend with the full CSS/SVG, tagged PDF and outline behavior.
- **No new mandatory PDF dependency.** The 1.0 `[pdf]` extra packages
  Playwright; a second backend, if it ships, is a separate optional extra.
- **Introduce the `PdfBackend` protocol only when a second backend is actually
  implemented.** A protocol with one implementation is speculative
  abstraction; keep `get_pdf_from_html(html, ...)` as the seam until then.
- If WeasyPrint is pursued, it stays **experimental**, behind an optional
  `[weasyprint]` extra, and must:
  - declare capabilities and fail clearly when an option is unsupported
    (never silently ignore `page_ranges`, `timeout` or options the installed
    WeasyPrint cannot honor);
  - deny outbound network access by default (data URIs, no remote fonts);
  - be compared against the gallery outputs and documented with its gaps.
- Backend selection is explicit (`pdf_options={"backend": ...}`) with an
  environment fallback; the report payload can never choose a backend.

## Consequences

- 1.0 keeps one supported PDF engine and one packaging path.
- WeasyPrint remains a research spike until it proves acceptable fidelity and
  support cost; it is not a 1.0 deliverable.
- When a second backend lands, the protocol needs capability negotiation and a
  compatibility test matrix, not just a shared function signature.

## Implementation note (2026-12-02)

The spike shipped behind the optional `[weasyprint]` extra:

- explicit selection: `pdf_options={"backend": "weasyprint"}`; environment
  fallback: `ISIS_REPORT_PDF_BACKEND=weasyprint`; Chromium stays the default.
- supported: `format`, `landscape`, `margin`, `width`/`height`, `tagged`
  (WeasyPrint 66+, `pdf_tags=True`) and `outline` (bookmarks from the headings;
  `outline=False` suppresses them). Rejected with a clear `ValueError`:
  `page_ranges`, `scale`, `timeout`, Playwright header/footer templates,
  `debug_dir`, `allowed_hosts` and right-to-left documents (WeasyPrint has no
  RTL support; `meta.direction="rtl"` must use Chromium). The backend blocks
  external URLs and accepts data URIs only.
- Windows needs a GTK/Pango runtime (the wheel does not bundle it; GTK3 3.24
  remains a manual option); Linux needs Pango/HarfBuzz from the system
  packages. The advisory `weasyprint` CI job covers Ubuntu, Windows (MSYS2
  Pango) and macOS (Homebrew), and runs the integration tests plus the text
  parity report; visual parity stays local because PyMuPDF is AGPL-3.0.

### Parity snapshot (2026-12-02)

`python scripts/compare_pdf_backends.py` compares the WeasyPrint output with
the committed Chromium gallery PDFs (text extracted with PyPDF; no browser):

| Payload | Pages (Weasy/Chromium) | Text similarity | WeasyPrint | Chromium |
| --- | --- | --- | ---: | ---: |
| board-pack | 2/2 | 0.974 | 25,176 B | 91,031 B |
| statement | 1/1 | 0.978 | 17,639 B | 82,468 B |

Page counts match and the text stays close, but this is a text-level snapshot,
not pixel parity. WeasyPrint files are much smaller and still need a visual
review of charts, fonts and table breaks before it can be called
gallery-compatible.

`python scripts/compare_pdf_visuals.py` rasterizes the same pages and writes a
side-by-side/diff report under `.jev/weasyprint-visuals/`:

| Payload | Page | Visual similarity |
| --- | ---: | ---: |
| board-pack | 1 | 0.9701 |
| board-pack | 2 | 0.9979 |
| statement | 1 | 0.9920 |

The CSS `@page` footer prints the generated date, page number and `powered by`
plus the same brand logo as Chromium, at the same 10px size, top alignment and
page-edge padding; text rasterization still differs. The divider rules use the
same light border color instead of WeasyPrint's black `hr` default. Header,
body text, page breaks and page count align. `outline=True` produces bookmarks
from the headings and `tagged=True` a tagged PDF (WeasyPrint 66+);
`outline=False` suppresses bookmarks. Remaining gaps: a small cumulative
vertical offset (1–7 pt) between text blocks, the footer page-number block is
centered on the page (Chromium's flex layout places it ~17 pt right of center),
and right-to-left documents are rejected rather than rendered. Chart bars, axis
and labels match; only that vertical flow offset moves them.

## Alternatives considered

- **Keep a single backend indefinitely.** Accepted for 1.0; revisit on demand.
- **Make WeasyPrint mandatory.** Rejected: heavier system dependencies and
  weaker CSS/SVG fidelity; tagged/outline support is narrower and RTL is not
  supported.
- **Shell out to wkhtmltopdf or a similar binary.** Rejected: unmaintained
  stacks and a larger security/support surface.

## Revisit triggers

- recurring requests for PDF generation without a browser;
- a WeasyPrint spike that passes the gallery with documented, acceptable gaps;
- CI/packaging support for the extra on Linux, Windows and macOS (advisory
  job).
