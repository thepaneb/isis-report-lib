# ADR-0002: Native Rust core - deferred

- **Status:** Deferred
- **Date:** 2026-11-30
- **Related:** [roadmap](../ROADMAP.md), [standards section 3.4](../STANDARDS.md)

## Context

The library already reuses foreign cores: Chromium (C++) through Playwright,
`cryptography` (Rust), and `MarkupSafe` (C). A future Rust extension could
accelerate the tabular engine (`layout.py` aggregates/sort/`$print_when`/
`running_balance` and `crosstab.py` pivots) or the XLSX writer, but the current
evidence does not justify it:

- `bench/bench.py --check` is a **smoke gate**: 300 rows, 5 orders, 2 repeats,
  with budgets of 2s/1s/3s/12s (HTML/CSV/XLSX/PDF). It cannot expose a 1M-row
  bottleneck.
- The recorded baseline is 3,000 rows: render 0.55s, CSV 0.53s, XLSX 1.8s.
- The 1M-record / 64 MiB quota is a **DoS cap**, not a performance target.
- The stated "adapters first" step (Arrow/Polars/DuckDB) is input
  compatibility; it does not accelerate the library's internal Python loops
  unless the pipeline itself starts using Arrow/Polars. That is a separate
  architectural decision.
- A Rust core is expensive to own: PyO3/maturin, wheels for Python 3.11-3.15
  across Linux/macOS/Windows, `cargo-audit`, hash-pinned toolchain,
  reproducible multi-platform wheels, SBOM, a pure-Python fallback and parity
  for `None`-last, `median`/`distinct` and determinism.

The project's current constraint is adoption, not CPU throughput.

## Spike measured and integrated (2026-12-09/10)

A PyO3 crate (`native/xlsx_core`, built locally, not shipped) writes the simple
table path with `rust_xlsxwriter`. With 100k detail rows, openpyxl took
**10.08 s**, while Python spec preparation (0.29 s) plus the native write
(0.66 s) took **0.94 s** - a **10.7x** speedup on the writer, with cell values
validated against the openpyxl workbook. `build_workbook` now uses the
extension when it is importable, and the full `generate_xlsx` path dropped from
**10.13 s to 1.29 s** (**7.9x** end-to-end), close to the Rust port's 1.60 s.

The fast path only covers the simple case: it falls back to openpyxl for
`cell_rules`, `color_scale`, `data_bar`, native charts, date/datetime cells,
empty-table notes and oversized integers. Shipping it still needs a wheel
matrix (Linux/macOS/Windows, Python 3.11-3.15 through abi3), the supply-chain
gate and parity tests in CI. **The gain is real and the code path is in place,
but distribution is deferred until after 1.1.0** to keep the release focused.

### 1M-row benchmark (2026-12-10, 999k detail rows)

The default 1M-record quota rejects a payload with 1M detail rows plus group
records (1,000,011), so the run uses 999k detail rows (999,011 records). Single
run, Windows, Python 3.14:

| Phase | Python (shipped) | + native XLSX |
| --- | ---: | ---: |
| shaping | 1.53 s | 1.51 s |
| HTML render | 58.6 s | 57.5 s |
| CSV export | 38.9 s | 39.4 s |
| XLSX export | 118.8 s | 12.3 s |

XLSX drops 9.6x with the native writer; HTML and CSV are now the CPU hotspots
(Babel formatting plus Python row loops), which is where a future native core
would matter. Profiling those phases shows roughly **half of the time in
`format_value`/Babel decimal formatting** and the rest in Jinja assembly and
Python row loops; cell styling is negligible. The locale/pattern caches are
already in place, so a further win would need a numerically equivalent fast
formatter proven byte-identical to Babel, not a safe micro-optimization.

Peak memory for the same run (`bench/bench.py --memory`, tracemalloc for the
Python heap plus a 20 ms RSS sampler; native allocations only appear in RSS):

| Phase | Python peak | RSS peak | + native XLSX (Python/RSS) |
| --- | ---: | ---: | ---: |
| shaping | 121 MiB | 139 MiB | 121 / 137 MiB |
| HTML render | 1041 MiB | 705 MiB | 1041 / 704 MiB |
| CSV export | 383 MiB | 494 MiB | 383 / 494 MiB |
| XLSX export | 2818 MiB | 6481 MiB | **432 / 594 MiB** |

The openpyxl workbook holds 6.5 GiB of RSS at 1M rows; the native writer needs
0.6 GiB (10.9x less), on top of the 9.6x speedup. Memory is now a stronger
argument for shipping the native core than latency.

### Distribution model (2026-12-13)

The native core ships as a **separate distribution**, `isis-report-core`,
built from `native/xlsx_core` with maturin, behind the optional `[core]` extra
(`pip install "isis-report-lib[xlsx,core]"`). This follows the "separate crate
behind an extra" model above and keeps the main package pure Python: hatchling
continues to build `isis_report_lib`, and a platform without a core wheel
still installs and falls back to openpyxl. `isis_report_lib.export` imports
`isis_report_core` when present.

The `Core wheels` workflow builds abi3 wheels (Python 3.11+) for Linux
x86_64/aarch64, macOS arm64/x86_64 and Windows x86_64. Publishing on `core-v*`
tags uses PyPI Trusted Publishing with the `pypi-core` environment.
`isis-report-core` 0.1.0 is published on PyPI with those five wheels; the
`[core]` extra takes effect in the next isis-report-lib release.

## Decision

- **Do not add a Rust core now.** Keep `layout.py`, `crosstab.py` and the XLSX
  writer in Python.
- **Measure before optimizing.** Add a realistic benchmark (100k and 1M rows,
  with phase timings for shaping, aggregation, rendering and export) before
  discussing a native rewrite. Do not gate CI on the large benchmark; use it
  for decisions.
- **Optimize Python first.** Look for repeated scans, uncached medians,
  `itertools`/`bisect` opportunities and avoidable materialization.
- **Consider optional Arrow/Polars for internal compute only if the benchmark
  proves the tabular engine is the bottleneck.** It must remain optional and
  keep the pure-Python path.
- **Keep `.toon` and `formatting.py` in Python.** Payloads are small and
  Babel/CLDR fidelity is a higher risk than the parser's speed.
- **Revisit only on a trigger** (below), not because the rewrite is
  technically possible.

## If a trigger fires

Shape a separate `isis-report-core` crate (`PyO3`/`maturin`) behind an optional
`[core]` extra, with a pure-Python fallback. Gate it with:

- parity tests (Hypothesis + the fuzz corpus) and the existing `bench_budgets`;
- no semantic change (`None`-last, `median`/`distinct`, determinism);
- the supply-chain gate in [STANDARDS section 3.4](../STANDARDS.md):
  `cargo-audit`, hash-pinned Rust toolchain, reproducible wheels and SBOM.

## Consequences

- No native build matrix or second implementation today.
- Performance work stays in Python or in optional, reversible dependencies.
- The roadmap keeps a short "evaluated, not committed" note instead of a
  full design.

## Alternatives considered

- **Rust core now.** Rejected: no measured bottleneck and high maintenance /
  supply-chain cost.
- **Mandatory Polars/Arrow.** Rejected: a heavy dependency for all users,
  including HTML/XLSX/CSV-only installs.
- **Cython.** Rejected for now: still a native build, with less ecosystem
  leverage than PyO3 and no clear win over Python optimizations.

## Revisit triggers

- a realistic 100k/1M-row benchmark exceeds the agreed budget for two
  consecutive releases;
- recurring user reports of latency or memory on real payloads;
- a customer or integration requires a native extension.
