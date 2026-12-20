# Protegendo entrada não confiável

Os *dados* do relatório são não confiáveis por design (escapados, nunca
executados); os *templates* são código (carregue só de fontes confiáveis). O
teto de quota do operador é autoritativo e vem ligado por padrão
(`DEFAULT_LIMITS`: 1M registros / 64 MiB); `meta.limits` no payload só pode
apertá-lo:

```python
# Teto do operador (vale para PDF, XLSX, CSV e HTML); o payload só pode reduzir.
generate_pdf(payload, limits={"max_rows": 10_000, "max_bytes": 1_048_576})
generate_pdf(payload, limits={})  # desliga o teto do operador (limits do payload ainda valem)

# Validar/aplicar cedo, sem renderizar (mesmas regras, levanta QuotaExceededError).
from isis_report_lib import check_quotas, normalize_limits

normalize_limits({"max_rows": 10_000})   # mapping validado
check_quotas(payload, limits={"max_rows": 10_000})
```

```bash
isis-report generate untrusted.toon -o out.pdf --max-rows 10000 --max-bytes 1048576
isis-report generate untrusted.toon -o out.pdf --unlimited   # opta por sair dos tetos do operador
```

```python
# http(s) de saída é negado por padrão no render; allow-list explícita de hosts.
# Isso deve vir do seu código/flags — nunca do payload em si.
generate_pdf(payload, allowed_hosts=["fonts.example.com", "127.0.0.1"])
```

```bash
isis-report generate report.toon -o out.pdf --allowed-hosts fonts.example.com
```
