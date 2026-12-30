# Starter presets

Ready-to-run payloads for common cases. Validate and render them with the CLI:

```bash
isis-report validate examples/presets/invoice.json
isis-report generate examples/presets/invoice.json -o invoice.pdf

isis-report generate examples/presets/bank-statement.json -o statement.pdf
isis-report generate examples/presets/audit-log.json -o audit.csv --format csv
```

Presets:

- `invoice.json` - invoice header + line items + currency totals.
- `bank-statement.json` - movements with a running balance.
- `audit-log.json` - filtered/sorted audit rows with risk highlighting.
