# CI and Docker

Use the composite GitHub Action in `.github/actions/render` to render a report
in a workflow (example:
[`examples/github-action.md`](https://github.com/thepaneb/isis-report-lib/blob/main/examples/github-action.md)):

```yaml
- uses: thepaneb/isis-report-lib/.github/actions/render@v1.0.0
  with:
    input: examples/sales_order.toon
    output: artifacts/report.pdf
    format: pdf            # pdf | xlsx | csv | html
    version: "1.0.0"      # optional; pin the PyPI release
```

Chromium is installed only when `format: pdf`; XLSX/CSV/HTML skip the browser
download. The action works on Ubuntu, macOS and Windows runners.

For a self-contained runner, build the Docker image (Chromium and fonts
included):

```bash
docker build -t isis-report .
docker run --rm -v "$PWD:/work" isis-report generate examples/sales_order.toon -o report.pdf
```

The image is locked to the release in `docker/requirements.in` (hash-pinned);
bump that file and run `bash scripts/lock-requirements.sh` for a new release.
It runs as UID 1000; on Linux, add `--user "$(id -u):$(id -g)"` if your host
user has a different UID.
