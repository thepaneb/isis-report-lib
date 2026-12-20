# Depurando um PDF

Para problemas de layout, fonte ou data URI, passe `debug_dir` para a API (ou
`--debug-dir` para o CLI):

```python
generate_pdf(payload, debug_dir="out/debug")
```

```bash
isis-report generate input.json -o report.pdf --debug-dir out/debug
```

Ele grava `report.html`, `report.png` e um `trace.zip` do Playwright. O dump é
opt-in, nunca é lido do payload e pode conter dados do relatório; proteja e
apague depois de usar. Cada artefato tem limite de 50 MiB.
