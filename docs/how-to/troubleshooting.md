# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ValueError: ... exceeding the max_rows limit (...)` | payload over the effective (operator ∩ payload) quota | raise the operator cap or shrink the input |
| `ValueError: Invalid meta.limits...` / `Unknown meta.limits key` | typo'd or non-positive limit | use `{max_rows, max_bytes}` positive ints |
| `ValueError: HMAC key must be at least 32 bytes` | short/legacy key on sign | generate a new key with `isis-report keygen` |
| `ValueError: Invalid allowed_hosts...` | scheme/port/path/wildcard in an entry | pass bare hostnames (`example.com`), one per `--allowed-hosts` |
| Remote images/fonts missing in the PDF | egress deny-by-default | add the host to `allowed_hosts` |
| `ValueError: ... nested too deeply ...` | hostile `.toon`/JSON/layout nesting | recursion is bounded by design; simplify the input |
| `ValueError: Template ... uses blocked constructs` | custom template reaches Python internals | sandboxed env: rewrite without attribute access |
| `INVALID: ...` from `verify` | modified file, wrong key or algorithm mismatch | check `.reason`; rotate keys via keyring instead of re-signing history |
| `Unknown chart kind` / `Unknown aggregate` / `Rule has no known operator` | typo in a spec value | use the documented value sets (error names them) |
| `Cannot guess ... format from extension` | unknown `-o` suffix | pass `--format` / `--input-format` explicitly |

Still stuck? Open an issue with the minimal payload reproducer (redact real
data) — see [Security policy](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md)
for vulnerability reports.
