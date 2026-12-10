# xlsx_core - native XLSX fast path (PyO3 + rust_xlsxwriter)

Optional native writer for the simple table case of
`isis_report_lib.export.build_workbook`. When the extension is importable,
`generate_xlsx` uses it automatically and falls back to openpyxl for anything
it does not cover (charts, data bars, cell rules, color scales, date values,
empty-table notes or oversized integers).

**It is not shipped yet**: there are no wheels on PyPI and the crate is not part
of the Python package build. Build it locally to enable the fast path.

## Measured result (100k detail rows, full `generate_xlsx` path)

| Path | Median |
| --- | ---: |
| openpyxl (extension absent) | 10.13 s |
| Native fast path | **1.29 s** |

That is a **7.9x** speedup end-to-end, close to the pure Rust port (1.60 s).
The writer alone (spec preparation + native write) measured 0.94 s vs 10.08 s
for openpyxl in the isolated spike.

## Build and enable

Requires Rust (MSVC toolchain on Windows) and Python 3.11+:

```bash
cd native/xlsx_core
cargo build --release
# Windows
cp target/release/_xlsx_core.dll ../../src/isis_report_lib/_xlsx_core.pyd
# Linux/macOS
# cp target/release/lib_xlsx_core.so ../../src/isis_report_lib/_xlsx_core.so
```

The extension is `abi3-py311`, so one build serves Python 3.11-3.15. The built
file is gitignored; `python -c "from isis_report_lib.export import _native_xlsx;
print(_native_xlsx())"` should print the module.

To validate: `python -m pytest tests/test_export.py -q` and
`python bench/bench.py --rows 100000 --orders 10 --no-pdf --repeats 1`.

## Scope of the fast path

Python still prepares the cell values (masks, `_native_value`,
`_guard_formula`) and passes plain values to Rust. The native writer handles
titles, subtitles, headers, totals, per-column number formats, sparse per-cell
number formats, widths, freeze panes, auto-filter and print titles.

Shipping it needs a wheel matrix (Linux/macOS/Windows), the supply-chain gate
and parity tests in CI; see ADR-0002.
