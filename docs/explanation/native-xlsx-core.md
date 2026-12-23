# Native XLSX core

The XLSX writer has an optional native core (`pip install "isis-report-lib[xlsx,core]"`, from
[`isis-report-core`](https://pypi.org/project/isis-report-core/)) built with PyO3 + `rust_xlsxwriter`. It is used
automatically when installed and falls back to openpyxl for charts, empty-table notes, Excel tables, total
formulas, data validation and location-based styles.

Capabilities are negotiated per core version (cell styles, date cells, data bars, explicit widths, spanners,
workbook properties and print footers): when an installed core is older and lacks one, that payload takes the
openpyxl path instead of losing the feature.

Measured on the reference benchmark (Windows, Python 3.14):

| Workload | openpyxl | native core |
| --- | ---: | ---: |
| 100k rows, full `generate_xlsx` | 10.13 s | **1.29 s** (7.9x) |
| 1M rows, XLSX phase | 118.8 s | **12.3 s** (9.6x) |
| 1M rows, peak RSS | 6.5 GiB | **0.59 GiB** (10.9x) |

The openpyxl fallback itself writes in write-only mode, so it stays at ~0.9 MiB of Python heap for 1M rows.

Workbook document properties (`meta.title`, `sub_title`, `company`, `source_note`
and `locale`) are written by core 0.5.0+; older cores fall back to openpyxl when
the payload carries them so the metadata stays exact.

The resolved print footer (`meta.footer`) is written by core 0.6.0+ on every
sheet, including Summary and Notes; older cores fall back to openpyxl when a
footer is present.
