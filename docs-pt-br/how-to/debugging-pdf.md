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

## Inspecionar a árvore de estrutura

Para PDFs marcados (por exemplo, saída PDF/UA), despeje a árvore de estrutura
como texto indentado ou JSON: roles, title/alt/actual text e folhas MCID. PDFs
sem marcação retornam uma lista vazia; arquivos criptografados precisam de
`--password-env` (a senha nunca vai em argv).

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

Isto é um auxílio de depuração para checagens de acessibilidade; a conformidade
continua sendo responsabilidade do veraPDF.
