# ADR-0003: Playwright PDF fidelity and operability

- **Status:** Accepted for 0.18
- **Date:** 2026-11-30
- **Related:** [ADR-0001](0001-pdf-backends.md), [roadmap](../ROADMAP.md), [gallery](../gallery.md)

## Context

`pdf.py` uses a shared, JavaScript-disabled browser context with a
deny-by-default route guard. The current `page.pdf` call covers format,
orientation, margins, header/footer, `tagged`, `outline` and CSS page size, but
leaves useful options unexposed:

- **`print_background` defaults to `false`**, so `data_bar`/`color_scale`
  fills and other CSS backgrounds wash out in the PDF even though the HTML and
  gallery show them.
- `scale`, `page_ranges` and explicit `width`/`height` are not available.
- Render logs, debug artifacts and the PDF timeout are not configurable.

## Decision

Ship the compatible Playwright enrichment in **0.18.0**:

- **`print_background`** exposed and **defaulting to `true`** so the PDF
  matches the HTML/gallery. `pdf_options={"print_background": False}` opts out.
  This is a documented behavior change, not a 1.0 breaking change.
- **`scale`** (0.1-2), **`page_ranges`** and explicit **`width`/`height`**.
  Precedence: explicit `pdf_options` > `meta.page` mapping > defaults.
- **`service_workers="block"`** at context creation; keep
  `bypass_csp=False` and `ignore_https_errors=False`.
- **Redacted render logs** for `console`, `pageerror` and `requestfailed`
  through `log_value`; a configurable PDF timeout; keep the
  `agenerate_many` semaphore.

Keep the shared JS-disabled context. In particular:

- **Do not add per-report `new_context(locale, timezone_id)`.** With JavaScript
  disabled, timezone has no effect, and a context per report would defeat the
  pool and complicate the cross-loop ownership rules. Locale formatting stays
  in `formatting.py`; the document's `<html lang>` already comes from the
  template.
- **Do not add `emulate_media(media="print")`.** `page.pdf()` already renders
  with print media; only a `color_scheme="light"` emulation is worth testing
  if the palette makes it necessary.
- **Do not add `set_content(wait_until=...)` or `wait_for_load_state()` by
  default.** `set_content` already waits for `load`; data-URI assets are
  embedded in the HTML. Add a wait only if a reproducible font/data-URI race
  appears.

Out of scope: `page.evaluate`/`add_script_tag` (violates JS-disabled),
cookies/storage/video/HAR replay, PDF/A (Chromium cannot emit it), and PAdES.

## Implemented in 1.0

The opt-in debug dump (rendered HTML, full-page PNG and Playwright trace)
landed behind ``debug_dir``/``--debug-dir``. It remains off by default,
outside the payload contract, capped at 50 MiB per artifact and documented as
potentially containing report data. It uses an isolated context with the same
JavaScript-disabled, service-worker-blocked and route-guard settings, so
tracing does not mix concurrent reports.

## Consequences

- PDF output matches the presented HTML for colored cells and data bars.
- The option surface grows; each new option needs validation and a test for
  precedence.
- `print_background=True` can increase PDF size slightly; users can opt out.
- The route guard and JS-disabled posture remain unchanged.

## Validation

- Unit tests for option mapping and precedence in `service.py`.
- A browser test that Chromium accepts the new options; the gallery remains the
  visual check for colored cells/backgrounds.
- Existing e2e PDF tests and the gallery outputs remain green.

## Alternatives considered

- **Keep `print_background=False` for compatibility.** Rejected: it preserves
  a known fidelity bug and contradicts the gallery.
- **Expose the raw Playwright API.** Rejected: leaks browser-specific details
  and bypasses validation/quotas.
- **Per-report contexts for locale/timezone.** Rejected for the reasons above.
