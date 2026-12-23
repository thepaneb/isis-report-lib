# xlsx_core - native XLSX fast path (PyO3 + rust_xlsxwriter)

Optional native writer for the simple table case of
`isis_report_lib.export.build_workbook`, distributed separately as
`isis-report-core` behind the `[core]` extra:

```bash
pip install "isis-report-lib[xlsx,core]"
```

When `isis_report_core` is importable, `generate_xlsx` uses it automatically and
falls back to openpyxl for anything it does not cover (charts, empty-table
notes, validations, Excel tables, total formulas, location-based `meta.style`
or oversized integers). Cell rules and color scales (0.2.0), date cells and
data bars (0.3.0), explicit widths and spanners (0.4.0), workbook document
properties (0.5.0) and print footers (0.6.0) are written by the core.

## Measured result (100k detail rows, full `generate_xlsx` path)

| Path | Median |
| --- | ---: |
| openpyxl (extension absent) | 10.13 s |
| Native fast path | **1.29 s** |

That is a **7.9x** speedup end-to-end, close to the pure Rust port (1.60 s).
The writer alone (spec preparation + native write) measured 0.94 s vs 10.08 s
for openpyxl in the isolated spike. At 1M rows the XLSX phase drops from
118.8 s to 12.3 s and peak RSS from 6.5 GiB to 0.6 GiB.

## Build locally

Requires Rust (MSVC toolchain on Windows) and Python 3.11+:

```bash
python -m pip install maturin
cd native/xlsx_core
python -m maturin build --release
python -m pip install target/wheels/isis_report_core-*.whl
```

The extension is `abi3-py311`, so one build serves Python 3.11-3.15.
`python -c "import isis_report_core"` should succeed afterwards.

To validate: `python -m pytest tests/test_export.py -q` and
`python bench/bench.py --rows 100000 --orders 10 --no-pdf --repeats 1`.

## Scope of the fast path

Python still prepares the cell values (masks, `_native_value`,
`_guard_formula`) and passes plain values to Rust. The native writer handles
titles, subtitles, headers, totals, per-column number formats, sparse per-cell
number formats, widths, freeze panes, auto-filter and print titles.

Wheels are built by `.github/workflows/core-wheels.yml` for Linux
x86_64/aarch64, macOS arm64/x86_64 and Windows x86_64; publishing on `core-v*`
tags needs the `isis-report-core` PyPI project with Trusted Publishing. See
ADR-0002 in the main repository.
