# xlsx_core - XLSX writer spike (PyO3 + rust_xlsxwriter)

Experimental native fast path for the simple table case of
`isis_report_lib.export.build_workbook`. **It is not shipped**: the crate is
not part of the Python package build and stays out of the release artifacts
until the integration decision (see ADR-0002).

## Measured result (2026-12-09, 100k detail rows)

| Path | Median |
| --- | ---: |
| openpyxl `build_workbook` | 10.08 s |
| Python spec preparation | 0.29 s |
| Native write (`_xlsx_core.write_workbook`) | 0.66 s |
| **Native total** | **0.94 s** |

That is a **10.7x** speedup for the XLSX builder; the end-to-end
`generate_xlsx` path would go from ~10.3 s to ~1.1 s (the pure Rust port
measures 1.60 s). Cell-by-cell validation against the openpyxl workbook passed
for every sheet.

## Scope of the fast path

Python still prepares the cell values (masks, `_native_value`,
`_guard_formula`) and passes plain values to Rust. The native writer handles
titles, headers, totals, per-column number formats, widths, freeze panes,
auto-filter and print titles.

It falls back to openpyxl when the report uses `cell_rules`, `color_scale`,
`data_bar`, native Excel charts or date/datetime cell values.

## Build and run

```bash
python -m pip install maturin
cd native/xlsx_core
python -m maturin build --release
python -m pip install target/wheels/xlsx_core-*.whl
cd ../..
python native/xlsx_core/spike_bench.py --rows 100000 --orders 10 --repeats 3
```

The module is `abi3-py311`, so one wheel serves Python 3.11-3.15.
