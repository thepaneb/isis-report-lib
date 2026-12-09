# OWASP ASVS 4.0.3 — Applicability Mapping

Scope: `isis_report_lib` as a **library** (no network listeners, no auth,
no sessions, no user management). Evaluation context: embedded use —
integrators pass dict/JSON/`.toon` payloads and ship PDF/XLSX/CSV/HTML
artifacts. Findings marked **L1** are the Level 1 bar; **L2/L3** notes show
where the project already meets higher levels. This is a self-assessment
against the public standard, not a certification.

Conventions: **Pass** (control implemented + tested), **Partial** (meets the
intent with documented limits), **N/A** (no such surface in this project).

## V1 — Architecture, Design and Threat Modeling

| Req | Lvl | Verdict | Evidence |
|---|---|---|---|
| 1.1.4 | L1L2 | Pass | Trust boundaries, components and data flows: `STANDARDS.md` §1–§3, `README.md` Security, this file |
| 1.1.5 | L1L2 | Pass | Architecture and connected services: `STANDARDS.md` §1 (pipeline, module map, Chromium pool) |
| 1.1.7 | L1L2 | Pass | `STANDARDS.md` + `AGENTS.md` are the secure-coding checklist; enforced by CI gates |
| 1.5.4 | L1L2 | Pass | Output encoding at the interpreter: Jinja `autoescape=True` at render time (`rendering.py`) |
| 1.7.1 | L1L2 | Partial | stdlib logging is used consistently, but there is no central log format/syslog — the host application owns log routing |
| 1.10.1 | L1L2 | Pass | git + protected `main` + required `gate` check; review approval is not enforced (single maintainer — see `ROADMAP.md`) |
| 1.11.1 | L1L2 | Pass | Components documented by security function (`STANDARDS.md` §1.2) |
| 1.14.3 | L2L3 | Pass | `pip-audit` gate and Dependabot warn/upgrade on outdated components |
| V1.2/V1.3/V1.4 (auth/session/access) | — | N/A | no identities, sessions or access decisions exist in the library |
| V1.6 (key lifecycle) | — | Partial | keys are bytes-in/never-logged with `key_id` rotation support; vault storage is the deployer's duty (documented in `STANDARDS.md` §3.3) |
| V1.8/V1.9 (data classification, encrypted comms) | — | N/A with note | the library neither classifies caller data nor opens connections; TLS/secret storage are deployer duties |

## V5 — Validation, Sanitization and Encoding

| Req | Lvl | Verdict | Evidence |
|---|---|---|---|
| 5.1.3 | L1L2 | Pass | Positive validation of layout/operators/masks (allow-listed values, fail-closed `ValueError`); free-text *data* is output-encoded instead of restricted |
| 5.1.4 | L1L2 | Partial | `pydantic` models + per-field schema checks; raw dict payloads are validated incrementally at build, not against the full JSON Schema (`payload_schema()` available) |
| 5.2.4 | L1L2 | Pass | No `eval`/`exec`/`pickle`/dynamic import (grep-verified; `ruff` S-gates it) |
| 5.2.5 | L1L2 | Pass | Autoescaped `SandboxedEnvironment`; sandbox violations raise fail-closed `ValueError` (`tests/test_security.py`) |
| 5.2.6 | L1L2 | Pass | `_inline_css` strips `<link>` stylesheets — rendering performs no server-side fetch (verified: remote `evil.css` hit the local listener before the fix, zero after) |
| 5.2.7 | L1L2 | Pass | SVG is generated, never user-supplied: numeric/geometry interpolation only, colors allow-listed/escaped, JS disabled at render |
| 5.3.1/5.3.2 | L1L2 | Pass | Context-correct HTML escaping; locales/Unicode preserved via Babel (`tests/test_formatting.py`) |
| 5.3.3 | L1L2 | Pass | Stored-XSS regression tests (`<script>`/event handlers render inert) |
| 5.3.9 | L1L2 | Pass | `FileSystemLoader` blocks `..`/absolute templates (tested); no file inclusion surface |
| 5.5.3 | L1L2 | Pass | JSON parsed with `json` only (no `eval`); RecursionError → `ValueError`; custom `.toon` parser depth-guarded |
| 5.2.2 | L1L2 | Pass | `DEFAULT_LIMITS` (1M records / 64 MiB) is enforced before shaping for every output; payload `meta.limits` may only tighten it; API `limits`, CLI `--max-rows/--max-bytes/--unlimited`; nesting depth is also bounded |
| V5.1.1/5.1.2/5.1.5, 5.2.1, 5.2.3, 5.2.8, 5.3.4–5.3.8, 5.3.10, 5.4.x, 5.5.2 | — | N/A | no HTTP params/redirects/WYSIWYG/mail/SQL/LDAP/OS-shell/XPath/XML parsing in scope |

## V6 — Stored Cryptography

| Req | Lvl | Verdict | Evidence |
|---|---|---|---|
| 6.2.1 | L1L2 | Pass | `verify_pdf` fails closed to `invalid`; `decrypt_pdf`/`audit_pdf_fonts` raise a generic `ValueError` on a missing/wrong password and never echo it |
| 6.2.2 | L2L3 | Pass | HMAC-SHA256, Ed25519 and AES-256 PDF encryption via `cryptography`/`pypdf`; no custom crypto (`signing.py`, `pdf_metadata.py`) |
| 6.2.3/6.2.4/6.2.6 | L1L2 | Pass | AES-256 (R6) PDF encryption via `pypdf`/`cryptography`; per-object random IVs from `secrets.token_bytes`, no library-selectable cipher |
| 6.2.5 | — | N/A | encryption algorithm/mode is fixed by ISO 32000 (AES-256 R6); the library offers no weak cipher or ECB option |
| 6.2.7 | L2 | Pass | Envelope (hash + metadata incl. `key_id`) is signed; tampering breaks verification |
| 6.2.8 | L2 | Pass | `hmac.compare_digest` for HMAC; Ed25519 verify is constant-time in `cryptography` |
| 6.3.1 | L1L2 | Pass | `secrets.token_bytes` for HMAC keys; keygen/sign enforce ≥32 bytes, while `verify_pdf` accepts legacy short keys with a rotation warning |
| 6.4.1/6.4.2 | L2L3 | Partial | Library never persists keys or PDF passwords and never logs them; rotation is supported in-library via `key_id`-selected keyrings (`verify_pdf` mapping/list, repeatable CLI `--key-file`); vault/HSM and password storage stay the deployer's duty |
| V6.1.x | — | N/A | PDF encryption is opt-in output protection, not PII at-rest storage; key/password storage and rotation policy stay with the deployer |


## V7 — Error Handling and Logging

| Req | Lvl | Verdict | Evidence |
|---|---|---|---|
| 7.1.1/7.1.2 | L1L2 | Pass | Secrets/keys are never logged and no payload bodies are logged; validation errors repr-escape the offending value; every log record is single-line encoded (7.3.1) |
| 7.3.1 | L1L2 | Pass | `logging_utils.log_value` escapes CR/LF/tabs, ANSI/control characters and Unicode separators; the package logger installs `LogEncodingFilter` as a safety net; tests cover CRLF/ANSI/U+2028 and the no-double-escape path |
| 7.4.1 | L1L2 | Pass | `verify_*` returns generic `invalid` verdicts; CLI exits `0/1/2` without internals |
| 7.4.2 | L1L2 | Pass | Fail-closed `ValueError` + `ImportError` hints across inputs, layout, export, signing |
| V7.2/V7.3.3/V7.3.4 | — | N/A | no authentication/access decisions or centralized log pipeline in the library |

## V8/V9/V11 — Data Protection, Communications, Business Logic

Mostly **N/A**: no caches, sessions, browser storage, listeners, TLS endpoints,
or multi-step business flows in the library. Volume quotas are operator-controlled
and on by default (12.1.1); payload limits can only tighten them.

## V10 — Malicious Code

| Req | Lvl | Verdict | Evidence |
|---|---|---|---|
| 10.1.1 | L3 | Pass | Semgrep SAST gates every PR/push/weekly (registry pack + custom `.semgrep/` rules) with SARIF to code scanning; `ruff` S-rules + `pip-audit` + `mypy` + 99% tests run in CI |
| 10.2.3 | L3 | Pass | Protected `main` + required `gate`; no hardcoded secrets/keys (verified); Gitleaks scans every PR/push/weekly with SARIF to code scanning, plus an optional pre-commit hook |
| 10.3.2 | L1L2L3 | Pass | No auto-update; no remote code execution (JS off, no link fetch, no dynamic imports); releases via OIDC trusted publishing |

## V12 — Files and Resources

| Req | Lvl | Verdict | Evidence |
|---|---|---|---|
| 12.1.1 | L1L2 | Pass | Operator quota caps (`DEFAULT_LIMITS`: 1M records / 64 MiB) enforced fail-closed in `prepare_report` for every output; payload `meta.limits` may only tighten, API `limits`, CLI `--max-rows/--max-bytes/--unlimited`; recursion guards bound nesting below that |
| 12.3.1/12.3.2/12.3.5 | L1L2 | Pass | Template names cannot escape the template dir (tested); user metadata never touches filesystem APIs |
| 12.3.3 | L1L2 | Pass | No remote file inclusion: `<link>` stripped, no URL-driven includes |
| 12.3.6 | L1L2 | Pass | No unverified CDN/remote libraries in output; JS disabled |
| 12.6.1 | L1L2L3 | Pass | Outbound http(s) from Chromium is deny-by-default via a per-page route guard; `allowed_hosts` (API/CLI only, never payload) allow-lists bare hostnames |

## V13 — API and Web Service

| Req | Lvl | Verdict | Evidence |
|---|---|---|---|
| 13.2.2 | L1L2 | Pass | `payload_schema()` + `ReportPayload` published; raw dicts validated against the envelope schema (known keys, correct types) in `prepare_report` fail-closed; deep field rules validated incrementally with `ValueError` |
| Rest of V13 | — | N/A | no HTTP API, sessions, cookies, CORS, GraphQL, or XML in the library |

## V14 — Configuration

| Req | Lvl | Verdict | Evidence |
|---|---|---|---|
| 14.1.3 | L2L3 | Partial | JS off, autoescape, sandbox, minimal browser flags per framework guidance; host/server hardening is the deployer's duty |
| 14.2.1 | L1L2 | Pass | `pip-audit` runs on every CI build |
| 14.2.4 | L2L3 | Pass | PyPI only + Dependabot; Actions SHA-pinned; dependency-review blocks vulnerable/copyleft deps on PRs |
| 14.2.5 | L2L3 | Pass | CycloneDX 1.6 `sbom.json` (reproducible, built from the release wheel in an isolated env) attached to every GitHub Release, stable and prerelease; Sigstore attestations (SLSA provenance + SBOM) verifiable with `gh attestation verify` |
| 14.3.2 | L1L2 | Pass | No debug mode, verbose errors, or tracebacks in outputs exist |
| Rest of V14 | — | N/A | no HTTP headers/CORS/server surface in the library |

## Gaps accepted (deliberate, tracked)

1. Secrets management (vault/HSM storage) lives with the deployer; rotation across keys is library-supported (`key_id` keyrings), and the library guarantees never-log/never-persist.
2. `verify_pdf` accepts legacy HMAC keys shorter than 32 bytes for existing seals (with a warning); new keys from keygen/sign are ≥32 bytes.
