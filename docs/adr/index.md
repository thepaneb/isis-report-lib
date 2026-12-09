# Architecture decision records

Short records for decisions that shape the library but do not need to live in
the roadmap. Each ADR states the context, the decision and what would make us
revisit it.

| ADR | Status | Decision |
| --- | --- | --- |
| [0001](0001-pdf-backends.md) | Accepted | Chromium stays the default PDF engine; WeasyPrint is an optional experiment |
| [0002](0002-native-core.md) | Deferred | No Rust core until a realistic benchmark or user demand justifies it |
| [0003](0003-playwright-pdf.md) | Accepted for 0.18 | Add Playwright PDF fidelity/operability options; keep the shared JS-disabled context |
| [0004](0004-pdf-compliance-encryption.md) | Accepted for 1.1 | Post-process PDF/A-2b/3b/4/4e/4f, PDF/UA, attachments and AES-256 encryption; fail closed on conflicts |

To add an ADR, copy the structure of an existing record, use the next number
and update this table. Use `Proposed`, `Accepted`, `Deferred`, `Rejected` or
`Superseded by ADR-NNNN` as the status.
