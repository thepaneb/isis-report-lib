# Solução de problemas

| Sintoma | Causa | Correção |
|---|---|---|
| `ValueError: ... exceeding the max_rows limit (...)` | payload acima da quota efetiva (operador ∩ payload) | aumente o teto do operador ou reduza a entrada |
| `ValueError: Invalid meta.limits...` / `Unknown meta.limits key` | limite com erro de digitação ou não positivo | use `{max_rows, max_bytes}` com inteiros positivos |
| `ValueError: HMAC key must be at least 32 bytes` | chave curta/legada na assinatura | gere uma nova chave com `isis-report keygen` |
| `ValueError: Invalid allowed_hosts...` | scheme/porta/path/wildcard em uma entrada | passe hostnames puros (`example.com`), um por `--allowed-hosts` |
| Imagens/fontes remotas faltando no PDF | egress negado por padrão | adicione o host a `allowed_hosts` |
| `ValueError: ... nested too deeply ...` | aninhamento hostil de `.toon`/JSON/layout | a recursão é limitada por design; simplifique a entrada |
| `ValueError: Template ... uses blocked constructs` | template custom alcança internals do Python | ambiente sandbox: reescreva sem acesso a atributos |
| `INVALID: ...` do `verify` | arquivo modificado, chave errada ou algoritmo incompatível | cheque `.reason`; rotacione chaves via keyring em vez de re-assinar o histórico |
| `Unknown chart kind` / `Unknown aggregate` / `Rule has no known operator` | erro de digitação em um valor da especificação | use os conjuntos documentados (o erro nomeia) |
| `Cannot guess ... format from extension` | sufixo de `-o` desconhecido | passe `--format` / `--input-format` explicitamente |

Ainda travado? Abra uma issue com o reprodutor mínimo (redija dados reais) —
veja a [Security policy](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md)
para relatos de vulnerabilidade.
