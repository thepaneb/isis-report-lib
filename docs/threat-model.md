# Threat model

This document complements the [security policy](security.md) and the
[ASVS self-assessment](ASVS.md). It describes what the library protects, who
can attack it and which controls mitigate each threat. It is reviewed with the
[standards](STANDARDS.md), not per release.

## System overview

`isis-report-lib` is a library, not a service. The host application decides
where payloads come from and where outputs go. One call turns a payload
(`meta`, `layout`/`sections`, `data`) into PDF, HTML, XLSX, CSV, Markdown, JSON
or text; PDF rendering happens in Chromium through Playwright.

## Assets

| Asset | Why it matters |
|---|---|
| Report data | May contain business or personal data; it is written into every output |
| Signing keys and secrets | A leaked HMAC secret or Ed25519 private key forges seals |
| PDF passwords | Encryption only protects anything if they stay secret |
| Host process and filesystem | The library runs inside the caller's process with its privileges |
| Output integrity | A tampered or mislabeled output (PDF/A, PDF/UA) misleads its reader |
| Release artifacts | A compromised wheel or core wheel would spread to every install |

## Trust zones

Following [STANDARDS §3.1](STANDARDS.md):

| Zone | Examples | Rule |
|---|---|---|
| Code (operator-trusted) | bundled/custom templates, CLI flags, keys, `allowed_hosts`, `pdf_options` | may execute; load templates only from trusted dirs |
| Schema (validated) | layout definitions, `meta`, `cell_rules`, colors, spanner/validation options | strict shape validation, escaped on output |
| Data (untrusted) | records, CSV/JSON cells, `.toon` values, embedded files read back | escaped, never executed, no network fetch |
| Output (untrusted context) | HTML opened in a browser or mail client, PDF/CSV/XLSX consumed downstream | must be safe to open |

## Actors

- A **malicious payload author** who controls `data`, `layout` or `.toon` text.
- A **malicious report consumer** who opens or processes the generated HTML,
  PDF or spreadsheet.
- A **network attacker** trying to make rendering fetch or leak resources.
- A **compromised dependency or registry account** in the supply chain.
- An **operator mistake** (bad configuration, weak key handling) - not an
  attacker, but a failure mode the library should make hard.

The **operator/host application is trusted**: it supplies templates, keys,
network policy and limits. A compromised operator process is out of scope.
CLI PDF flags are operator-trusted; `generate` reads encryption passwords only
from the environment variables named by `--user-password-env`/`--owner-password-env`
(never argv) and never logs them.

## Threats and controls

| # | Threat | Controls | Residual risk |
|---|---|---|---|
| 1 | Stored XSS through report data in HTML | Jinja `autoescape` on; only pre-built SVG and escaped-first markdown may be `Markup`; `Markup` outside `charts` is a Semgrep failure | A custom template that marks data safe |
| 2 | Server-side template injection | `SandboxedEnvironment`; templates come from operator dirs; blocked constructs raise `TemplateError` | A malicious operator-supplied template is code by definition |
| 3 | SSRF / remote resource fetch while rendering | Deny-by-default route guard in Chromium; `allowed_hosts` is API-only; `<link>` stylesheets are stripped before inlining; no payload URL is fetched (images are data URIs) | An allow-listed host |
| 4 | Formula injection in CSV/XLSX | `_guard_formula` prefixes `= + - @`, tab and CR; numeric values are never prefixed | A formula typed by the operator (live totals are opt-in) |
| 5 | Path traversal / file inclusion | Payloads never name paths: templates come from `template_dir`, images are data URIs, attachments are bytes; `FileSystemLoader` rejects `..` and absolute names | Operator-provided paths |
| 6 | Resource exhaustion (DoS) | Operator quotas (1M records / 64 MiB by default, payload may only tighten), nesting depth limits, 64 MiB attachment cap, 1024 attachment cap, 2 MiB image cap, PDF timeout | A payload under the quota but slow to render |
| 7 | Malicious PDF input (reading, decrypting, attachments) | pypdf parses in-process; size/name-tree depth caps; passwords are never echoed; `decrypt_pdf` returns unprotected bytes explicitly | Bugs in third-party parsers (pypdf, pyarrow, openpyxl) |
| 8 | Secret leakage through logs or errors | Single-line log encoding (`log_value`), no payload values in validation errors, passwords never interpolated, CLI encryption passwords come only from environment variables (never argv); CodeQL/Semgrep in CI | Host application logging the payload itself |
| 9 | Prompt injection when a report is fed to an LLM | Documented: reports are data, not instructions; `render_text` wraps the content in `REPORT DATA` delimiters and strips invisible characters | The downstream agent ignoring the boundary |
| 10 | PDF metadata/attachment abuse | Metadata and attachments come only from operator options, never from the payload; CLI `--attach` paths are operator-supplied and keep the attachment caps | An operator embedding sensitive data on purpose |
| 11 | Seal forgery or replay | HMAC-SHA256 with `compare_digest` or Ed25519; key ids for rotation; canonical JSON body; short legacy keys warn | Key theft, and it is a seal, not PAdES |
| 12 | Overstated conformance (PDF/A, PDF/UA) | Outputs are markers, are validated with veraPDF in CI (11 PDF/A profiles, PDF/UA-1/2 and the 4e/4f + UA-2 combinations) and are documented as not a certification | A validator gap or an unusual document |
| 13 | Supply-chain compromise | Hash-pinned locks, GuardDog, CodeQL/Semgrep/gitleaks, CycloneDX SBOM, Sigstore provenance, Trusted Publishing, pinned GitHub Actions, `cargo-deny` for the core | A new, unreviewed dependency bump |
| 14 | Browser or Chromium compromise | JavaScript disabled, service workers blocked, network denied by default, isolated context | A Chromium 0-day |

## Out of scope

- Compromise of the host process, the operating system or the user's machine.
- A malicious operator (they can already read the data and keys).
- Confidentiality of reports at rest - the caller stores them.
- Encryption of the PDF as a substitute for access control on the host.
- Timing side channels in report shaping.

## Accepted risks

- Chromium is a large attack surface, but it is the fidelity choice
  ([ADR-0001](adr/0001-pdf-backends.md)); JS is off and the network is denied.
- PDF/A and PDF/UA conformance is a marker, not a certificate.
- The signature is a tamper-evident seal, not a qualified electronic
  signature.
- Optional dependencies (`pypdf`, `openpyxl`, `pyarrow`, `weasyprint`) are the
  parsers of hostile files; keep them patched (Dependabot + `pip-audit`).

## Reporting

Suspected vulnerabilities go through the private advisory flow in
[SECURITY.md](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md),
never a public issue.
