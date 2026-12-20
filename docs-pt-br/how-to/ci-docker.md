# CI e Docker

Use a GitHub Action composta em `.github/actions/render` para renderizar um
relatório em um workflow (exemplo:
[`examples/github-action.md`](https://github.com/thepaneb/isis-report-lib/blob/main/examples/github-action.md)):

```yaml
- uses: thepaneb/isis-report-lib/.github/actions/render@v1.0.0
  with:
    input: examples/sales_order.toon
    output: artifacts/report.pdf
    format: pdf            # pdf | xlsx | csv | html
    version: "1.0.0"      # opcional; fixa a release do PyPI
```

O Chromium só é instalado quando `format: pdf`; XLSX/CSV/HTML pulam o download
do navegador. A action funciona em runners Ubuntu, macOS e Windows.

Para um runner autocontido, construa a imagem Docker (Chromium e fontes
incluídos):

```bash
docker build -t isis-report .
docker run --rm -v "$PWD:/work" isis-report generate examples/sales_order.toon -o report.pdf
```

A imagem é fixada na release em `docker/requirements.in` (com hashes fixos);
atualize esse arquivo e rode `bash scripts/lock-requirements.sh` para uma nova
release. Ela roda como UID 1000; no Linux, adicione
`--user "$(id -u):$(id -g)"` se o usuário do host tiver outro UID.
