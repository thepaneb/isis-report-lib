# ADR-0004: PDF compliance, attachments and encryption post-processing

- **Status:** Accepted for 1.1
- **Date:** 2026-12-08
- **Related:** [ADR-0001](0001-pdf-backends.md), [ADR-0003](0003-playwright-pdf.md), [roadmap](../ROADMAP.md)

## Context

Chromium remains the default PDF engine (ADR-0001) and cannot emit PDF/A or
PDF/UA. The Rust port already offers PDF/A-2b/3b, PDF/UA, embedded files and
AES-256 encryption, and consumers ask for archival and protected exports.
WeasyPrint is an experimental backend and cannot provide the same guarantees.
PDF/A-4 is based on PDF 2.0; PDF/A-4f adds the embedded-files profile used by
hybrid invoice formats, PDF/A-4e covers engineering content and PDF/A-4 is the
base profile.

## Decision

Post-process the Chromium PDF with `pypdf` (the optional `[pdf]` extra), in a
single ordered pass:

1. Info/XMP metadata, `/Lang`, `/MarkInfo`, `/ViewerPreferences`.
2. PDF/A output intent with the bundled unmodified `sRGB2014.icc` and
   `pdfaid` XMP; PDF 1.7 header for 2b/3b, PDF 2.0 for 4/4e/4f (with
   `pdfaid:rev=2020`).
3. Embedded files through `add_attachment`, also listed in `/AF`.
4. AES-256 encryption with user/owner passwords and permission flags.

Rules:

- **PDF/A-2b rejects attachments**; PDF/A-3b accepts them. **PDF/A-4 base only
  allows embedded files that are themselves PDF/A**, which the library cannot
  verify, so arbitrary attachments are rejected there; **PDF/A-4e** accepts
  arbitrary embedded files and **PDF/A-4f requires at least one**. Every
  PDF/A-4 variant uses PDF 2.0 and omits the deprecated Info dictionary.
  Regular PDFs accept attachments too. Attachments are bytes from operator
  options, unique non-empty names, explicit MIME type, 64 MiB aggregate cap;
  no paths or URLs.
- **PDF/A-1b writes PDF 1.4 without an Info dictionary** (PDF/A-1 XMP must
  mirror every Info entry) and adds CIDSet streams to the Type0 font
  descriptors, covering the CIDs used in page and form content plus the `/W`
  widths. It rejects attachments and PDF/UA-1.
- **PDF/A-4 cannot be combined with PDF/UA-1**; use PDF/UA-2 instead.
- **PDF/UA-2 requires PDF 2.0**: it combines with PDF/A-4 (4/4e/4f) or with no
  PDF/A profile, never with PDF/A-2b/3b. `pdf_ua` and `pdf_ua2` are mutually
  exclusive. After writing the `pdfuaid:part=2`/`rev=2024` XMP, the library
  repairs Chromium's structure tree: PDF 2.0 structure namespace, content items
  wrapped in `P`/`TD`/`TR`/`LBody`/`Span`, `NonStruct` flattened, table rows
  padded, `/P` entries fixed, figures given `/Alt`, and outline/link
  destinations rewritten as structure destinations. This follows the Rust
  port's approach and is validated with veraPDF `ua2`.
- **Encryption conflicts with PDF/A and PDF/UA.** Fail closed instead of
  emitting a document that claims conformance it cannot keep.
- **Encryption uses AES-256 (R6) only**, never RC4/AES-128. Passwords come from
  API configuration only, never from the payload, are length-capped (127 UTF-8
  bytes), and are never logged. A missing owner password defaults to the user
  password; an explicitly empty owner password with a user password is rejected.
- **Sign after encryption.** `sign_pdf` appends its seal over the final bytes;
  applying metadata, attachments or encryption after signing invalidates it.
- **WeasyPrint rejects** `pdf_ua`, `pdf_ua2`, `pdf_a`, `attachments`, `encryption`
  and `metadata`; these features remain Chromium-only.
- PDF/UA-2 is not supported: Chromium's tagged output fails three structural
  PDF/UA-2 rules under veraPDF - the `Document` element is not in the PDF 2.0
  namespace (8.2.5.2-2), outline/link destinations are not structure
  destinations (8.8-1), and `Document` contains content items directly
  (Table 5). PDF/UA-1 remains the accessible profile.

These are **markers, not certification**: validate with veraPDF before
claiming conformance. AES-256 provides confidentiality only when the password
is handled out of band; it is not a digital signature.

## Consequences

- Archival and protected exports share one deterministic post-processing path.
- The `[pdf]` extra pulls `pypdf` and `cryptography`; reports that do not use
  these options keep the Chromium-only path and skip the extra work.
- A malformed option fails before rendering where possible; conflicts fail
  closed with a `ValueError` naming the option, not secret values.
- Consumers must store passwords/keys outside the report and sign last.

## Validation

- Unit tests for Info/XMP, output intents, attachment round-trips, AES-256
  (`/V 5`, `/R 6`, `/CFM /AESV3`), permissions, owner override, every
  validation error and the conflict matrix.
- PDF/A-4 base/4e behaviour, validation, real Chromium e2e for PDF/UA, PDF/A-3b,
  PDF/A-4, PDF/A-4e and PDF/A-4f (with attachments), and AES-256.
- An encrypted PDF can still be signed and verified; the reader decrypts it.
- veraPDF 1.30.4 passes the reference PDF/A-1b, PDF/A-2b, PDF/A-3b, PDF/A-4,
  PDF/A-4e, PDF/A-4f, PDF/UA-1 and PDF/UA-2 samples (plus the 4e/4f + UA-2
  combinations); it remains the external conformance check.

## Alternatives considered

- **Wait for Chromium PDF/A support.** Rejected: not available and not on a
  near-term roadmap.
- **Generate PDF/A with WeasyPrint.** Rejected: experimental backend, different
  layout/fidelity, and no tagged/PDF-UA parity.
- **RC4 or AES-128 for compatibility.** Rejected: deprecated by ISO 32000-2.
- **Encrypt after signing.** Rejected: it invalidates the seal.
- **Allow PDF/A with encryption.** Rejected: the standards conflict; silently
  dropping one would misrepresent the output.
