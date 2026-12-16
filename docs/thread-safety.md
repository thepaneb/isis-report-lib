# Thread safety and free-threaded Python

This page states what may be shared across threads (with or without the GIL)
and what must not be. It is reviewed with the [standards](STANDARDS.md).

## Safe to use from several threads

- **Pure functions** - formatting, layout shaping, CSV/Markdown/JSON/text
  exports, `sign_pdf`/`verify_pdf`, `audit_pdf_fonts`, `decrypt_pdf`,
  `list_pdf_attachments`, `extract_pdf_attachment`. They keep no mutable
  module state beyond caches.
- **Caches** - `functools.lru_cache` (locale and number patterns) is
  thread-safe. The Jinja environment cache (`rendering._envs`) and the logging
  filter flag (`logging_utils._installed`) use check-then-act: a race can build
  two identical objects and keep the last one, which is harmless.
- **Independent payloads** - each call works on its own dicts; the library
  does not mutate the caller's payload.
- **Per-call objects** - create one `Report` or `TabularReportService` per
  call (the API does); instances keep per-execute state.

## Not safe to share

- **The browser pool** (`pdf._browser`, `_context`, `_owner_loop` and the
  module-level `asyncio.Lock`). It is designed for one event loop at a time.
  The lock is bound to the loop that first uses it, and the reset logic
  deliberately *abandons* state owned by another loop instead of closing it.
  Two threads with separate loops would fight over the same globals.
- **A single service instance** - `TabularReportService` stores `_meta`,
  `_page` and `_printed_at` while executing.

Guidance: keep PDF generation on one event loop per process and use
`agenerate_many` for concurrency; use separate processes when you need
independent pools. HTML/XLSX/CSV/Markdown/JSON/text exports have no such
constraint.

## Free-threaded builds (3.13t/3.14t)

On free-threaded CPython the GIL no longer serializes our code:

- The pure paths above rely on thread-safe caches and immutable inputs, which
  the concurrency test exercises.
- The browser pool's protection is loop confinement, not a thread lock; it
  stays correct only under the guidance above.
- The optional native core (`isis_report_core`) is a PyO3 abi3 extension and
  has **not** been audited for free-threading; treat it as unsupported there.
- Third-party dependencies (Playwright, pypdf, openpyxl, Jinja2, Babel) have
  their own support statements - check them before deploying on a
  free-threaded interpreter.

## Testing status

`tests/test_concurrency.py` runs the CSV, reproducible XLSX and HTML exports
from several threads and compares them with the single-threaded output. That
proves logical thread safety, not absence of data races; an advisory CI job
(`free-threaded (3.14t)`) runs the pure export tests on a GIL-free build with a
per-test timeout.
