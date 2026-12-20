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
