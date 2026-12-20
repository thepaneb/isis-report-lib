# Debugging a PDF

For layout, font or data-URI issues, pass `debug_dir` to the API (or
`--debug-dir` to the CLI):

```python
generate_pdf(payload, debug_dir="out/debug")
```

```bash
isis-report generate input.json -o report.pdf --debug-dir out/debug
```

It writes `report.html`, `report.png` and a Playwright `trace.zip`. The dump is
opt-in, is never read from the payload, and may contain report data; protect it
and delete it after use. Each artifact is capped at 50 MiB.

## Inspect the structure tree

For tagged PDFs (for example PDF/UA output), dump the structure tree as
indented text or JSON: roles, title/alt/actual text and MCID leaves. Untagged
PDFs return an empty list; encrypted files need `--password-env` (the password
is never passed in argv).

```bash
isis-report structure report.pdf
isis-report structure report.pdf --json
isis-report structure encrypted.pdf --password-env PDF_PASSWORD
```

```python
from isis_report_lib import inspect_pdf_structure, structure_text

tree = inspect_pdf_structure(pdf_bytes)
print(structure_text(tree))
```

This is a debugging aid for accessibility checks; conformance remains
veraPDF's job.
