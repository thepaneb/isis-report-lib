# Hardening untrusted input

Report *data* is untrusted by design (escaped, never executed); *templates*
are code (load only from sources you trust). The operator quota cap is
authoritative and on by default (`DEFAULT_LIMITS`: 1M records / 64 MiB);
payload `meta.limits` may only tighten it:

```python
# Operator cap (applies to PDF, XLSX, CSV and HTML); payload can only lower it.
generate_pdf(payload, limits={"max_rows": 10_000, "max_bytes": 1_048_576})
generate_pdf(payload, limits={})  # disable the operator cap (payload limits still apply)

# Validate/enforce early without rendering (same rules, raises QuotaExceededError).
from isis_report_lib import check_quotas, normalize_limits

normalize_limits({"max_rows": 10_000})   # validated mapping
check_quotas(payload, limits={"max_rows": 10_000})
```

```bash
isis-report generate untrusted.toon -o out.pdf --max-rows 10000 --max-bytes 1048576
isis-report generate untrusted.toon -o out.pdf --unlimited   # opt out of the operator caps
```

```python
# Outbound http(s) is denied by default at render time; allow-list hosts explicitly.
# This must come from your code/flags — never from the payload itself.
generate_pdf(payload, allowed_hosts=["fonts.example.com", "127.0.0.1"])
```

```bash
isis-report generate report.toon -o out.pdf --allowed-hosts fonts.example.com
```
