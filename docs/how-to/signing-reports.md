# Signing reports

The signing API is a tamper-evident *seal*, not Adobe PAdES: it proves origin
and integrity to `verify_pdf` holders, without CAs or timestamps.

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

Key rotation without flag days: verify against a `{key_id: key}` mapping or an
ordered key list — the envelope `key_id` selects first, the rest are tried in
order. Retire the old key once its seals expire out of circulation.
`verify_pdf` never raises: malformed blocks, keys or algorithms report
`invalid` — always check `.valid`.

HMAC keys must be **at least 32 bytes** (`generate_hmac_key`/`sign_pdf`);
`verify_pdf` still accepts legacy short keys for existing seals and reports a
warning in `info.details`. Key files should be `0600`; add
`--require-key-permissions` to `sign`/`verify` to fail instead of warn on POSIX
when the file is group/other-readable.

## Signing Factur-X invoices

Generate the hybrid invoice first with the application-supplied CII XML
(`FacturX` / `pdf_options={"factur_x": ...}` or `--factur-x`), which selects
PDF/A-3b and embeds `factur-x.xml`; then seal the resulting PDF with `sign_pdf`
or `isis-report sign`. Inspect the embedded XML with `list_pdf_attachments` /
`extract_pdf_attachment` or `isis-report inspect`. The seal is not PAdES and
does not validate the invoice: validate the CII XML with external Factur-X
tooling and the PDF/A-3b output with veraPDF (including the final signed bytes
if conformance must survive sealing).
