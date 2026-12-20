# Assinatura de relatórios

A API de assinatura é um selo de origem/integridade, não PAdES da Adobe: prova
origem e integridade para quem tiver `verify_pdf`, sem CAs ou carimbos de tempo.

```bash
isis-report keygen -o secret.key
isis-report sign report.pdf --key-file secret.key --key-id portal-1 -o report.signed.pdf
isis-report verify report.signed.pdf --key-file secret.key   # exit 0 = VALID
```

```python
from isis_report_lib import generate_hmac_key, sign_pdf, verify_pdf

secret = generate_hmac_key()
signed = sign_pdf(pdf_bytes, secret, key_id="portal-1")
assert verify_pdf(signed, secret).valid  # .reason/.alg/.sha256/.key_id/.issued_at
```

Rotação de chaves sem flag days: verifique contra um mapeamento `{key_id: key}`
ou uma lista ordenada — o `key_id` do envelope escolhe primeiro, os demais são
tentados em ordem. Aposente a chave antiga quando os selos dela saírem de
circulação. `verify_pdf` nunca levanta: blocos, chaves ou algoritmos malformados
retornam `invalid` — sempre cheque `.valid`.

Chaves HMAC precisam ter **pelo menos 32 bytes** (`generate_hmac_key`/`sign_pdf`);
`verify_pdf` ainda aceita chaves curtas legadas para selos existentes e reporta
um aviso em `info.details`. Arquivos de chave devem ser `0600`; adicione
`--require-key-permissions` a `sign`/`verify` para falhar em vez de avisar no
POSIX quando o arquivo for legível por grupo/outros.
