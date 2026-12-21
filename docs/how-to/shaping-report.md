# Shaping the report

Omit `layout` to infer columns from the data. Nest a list under a key and
each parent becomes a group with its own detail table (several detail lists
per item are allowed); deeper nesting renders as sections:

```python
payload = {
    "meta": {"title": "By company"},
    "layout": {"company": {"label": "Company", "format_mask": "str", "alignment": "left"}},
    "data": [{"company": "ACME", "orders": [{"order": 1}, {"order": 2}]}],
}
```

Behavior is declarative, not positional — the document adapts to the data:

- `meta.page` (`size`, `orientation`, `margins`) drives the PDF page; explicit `pdf_options` win.
- `meta.footer` (or `layout.$footer` for tabular payloads) adds footer content: a string or `{"text": "...", "field": "..."}`. `text` keeps newlines as separate lines; the optional field is read from the first record and formatted with its layout `format_mask`/`timezone`/`rounding`/`substitutions`/`missing_text` (`{value}` or `{field_name}` in `text` is replaced, otherwise the value is appended); a field object can override those options. PDF renders it on every page (with the standard timestamp/page/brand row); DOCX writes the same resolved lines to section footers and XLSX writes them to the print footer (without PDF branding/page numbers). Unset leaves the existing footer unchanged, `pdf_options.footer_template` still wins and PDF/UA disables the page footer.
- `meta.direction` accepts `"ltr"` (default) or `"rtl"`; it sets the document direction and maps logical left/right alignment for tables, crosstabs and images.
- `pdf_options` also accepts `print_background` (default true), `scale` (0.1-2), `page_ranges`, `width`/`height` (both, overriding `format`) and `timeout` in milliseconds; see the README table.
- `pdf_options={"pdf_ua": True}` writes PDF/UA-1 catalog markers and XMP (Chromium only) and disables the page header/footer; `metadata` overrides `title`/`author`/`subject`/`keywords`/`language`/`creator`. `pdf_ua2=True` writes the PDF/UA-2 marker (PDF 2.0) and repairs the structure tree; it combines with PDF/A-4. Use `audit_pdf_fonts(pdf_bytes)` to check that fonts are embedded; encrypted PDFs take `password=` or `decrypt_pdf(pdf_bytes, password)`. `verify_pdf` reads encrypted PDFs without the password (the seal is appended in clear text). This is not a conformance certification; validate with veraPDF.
- `pdf_a="1a"`/`"1b"`/`"2a"`/`"2b"`/`"2u"`/`"3a"`/`"3b"`/`"3u"`/`"4"`/`"4e"`/`"4f"` adds the sRGB ICC output intent and `pdfaid` XMP; `attachments=[{"name": ..., "data": b"...", "mime_type": ...}]` embeds files. PDF/A-3 and 4e accept attachments, PDF/A-1 and 2 reject them, and PDF/A-4f (PDF 2.0) requires at least one; PDF/A-4 base rejects arbitrary attachments (embedded files must be PDF/A). PDF/A-1 is PDF 1.4 with CIDSet streams and no Info dictionary; PDF/A-1 rejects transparency and JPEG 2000 with an actionable error; all PDF/A-4 variants omit the Info dictionary and combine with PDF/UA-2, not PDF/UA-1. Validate with veraPDF.
- `pdf_options={"factur_x": FacturX(xml, level="en16931")}` (a mapping, XML string, `PdfProfile().with_factur_x(...)` or CLI `--factur-x FILE --factur-x-level LEVEL`) embeds an application-supplied Factur-X/ZUGFeRD CII XML as `factur-x.xml` (`/Data`) in PDF/A-3b with the `fx` XMP extension schema. `pdf_a` must be omitted or `"3b"`; encryption and other PDF/A profiles are rejected, as are empty, oversized (> 8 MiB) or `DOCTYPE`/`ENTITY` XML inputs. Levels are `minimum`, `basic-wl`, `basic`, `en16931` (default) and `extended`. The library does not generate or schema-validate the CII XML: the application owns it and must validate it with external Factur-X tooling; the PDF/A-3b markers are not a certification (validate with veraPDF).
- `encryption={"user_password": ..., "owner_password": ..., "permissions": {...}}` uses AES-256; passwords come only from `pdf_options` and are never logged. Use a distinct `owner_password` when permissions matter; it cannot be combined with PDF/A/PDF/UA, and you should sign after generating the encrypted bytes.
- `list_pdf_attachments(pdf_bytes, password=...)` / `extract_pdf_attachment(pdf_bytes, name, password=...)` read embedded files; the CLI exposes them through `isis-report inspect` (password via `--password-env`, never argv). `inspect_pdf_security(pdf_bytes, password=...)` reports the cipher, V/R, key length, metadata encryption and permissions. `isis-report generate` exposes these PDF options as `--pdf-a`, `--pdf-ua`, `--pdf-ua-2`, `--author`/`--subject`/`--keywords`, `--attach`, `--user-password-env`/`--owner-password-env`/`--permissions` and `--reproducible`; encryption passwords come only from the named environment variables and are never logged. `write_csv(payload, stream)` / `write_xlsx(payload, stream)` stream the exports to a file-like object; at 1M rows the CSV peak drops from 52 MiB to 0.3 MiB.
- `generate_xlsx(payload, xlsx_options={"excel_table": True})` wraps each data table in an Excel table (ListObject with its own filter and structured reference); it disables the native fast path.
- `aggregate` (`sum|count|avg|min|max|median|distinct`) adds group footers, detail `tfoot` and a grand summary.
- `$print_when` keeps only matching rows; `$order_by` sorts them (nulls last); `$page_break: "before"|"after"` starts a new page per group; `$caption` titles a detail list; `$row_rules` styles whole rows (`[{field, equals, background}]`).
- `visible` / `visible_when` hide columns; `cell_rules` tint cells by value (first match wins) and support column-relative `max`/`min`/`above_average`.
- `missing_text` names `None` explicitly; `substitutions` map raw values before formatting.
- `footnote` (`"text"` or `{"mark", "text"}`) annotates a column label; notes render per report/section, in the XLSX `Notes` sheet and as CSV `# [mark]` lines.
- `color_scale: {min, max}` gradients and `data_bar: true` in-cell bars (HTML/PDF) and native Excel bars (XLSX) visualize magnitude; `meta.summary_side` moves the grand summary.
- `meta.style` sets color, background, bold and italic per document location: `header`, `title`, `subtitle` and `summary` (HTML, XLSX and DOCX); DOCX also applies the `meta.theme`/`meta.accent_color` brand color to headings and table headers, repeats table header rows and maps field `width` to Word columns (`%` of usable width, `ch` as 0.1 in per character).
- Field `markdown: true` renders a safe Markdown subset (`**bold**`, `*italic*`, `` `code` ``) in HTML/PDF; the text is escaped first and CSV/XLSX keep the plain text.
- `xlsx_options={"totals_formula": True}` writes live `SUBTOTAL` formulas in the total rows, and field `validation: {type: "list"|"number", ...}` adds Excel data validation to the column. `xlsx_options={"reproducible": True}` fixes the zip timestamps and document dates for byte-stable output; `{"merge_title": True}` merges the title/subtitle across the columns (it uses the random-access writer); `{"native_sparklines": True}` writes real Excel sparklines for `sparkline` columns (the numbers go to hidden helper columns).
- `pdf_options={"reproducible": True}` normalizes the PDF/XMP timestamps and derives a stable trailer `/ID` (set a fixed `meta.printed_at`; incompatible with encryption).
- Prefer builders? `PdfProfile().with_pdf_a("2b").with_metadata(PdfMetadata().with_title("T")).to_dict()` produces the same `pdf_options` dict (`PdfPermissions`/`PdfEncryption` chain into it too).
- To preview while editing: `isis-report serve payload.toon --open` starts a local server (127.0.0.1) that re-renders the HTML on every reload; add `--watch` to reload the page automatically when the payload or templates change.
- New project? `isis-report init my-report` scaffolds `payload.json`, `templates/report.jinja` and a `README.md` ready to run.
- Custom masks: `register_mask("stars", lambda value, field: "★" * int(value))` (or an `isis_report_lib.masks` entry point); `available_masks()` lists them.
- Themes (brand kits): `meta.theme: "forest"` (or `mono`, `sunset`, `ocean`, `slate`, `midnight`, `default`) or an object `{brand_color, strips, header_contrast, font}` merged over the `default` tokens; `meta.accent_color` still wins over the brand color.
- Watermark and media: `Watermark("DRAFT").with_opacity(0.1).to_dict()` and `Media.image(png_bytes)` (a data URI, validated on use).
- Cell tooltips: field `tooltip: "text"` (static) or `tooltip_field: "<other field>"` adds a `title` attribute in HTML.
- Image cells: field `image: true` renders a data-URI image value as an `<img>` in HTML/PDF (the media gate validates it); CSV/XLSX keep the column label.
- Field `spanner: "Group"` puts consecutive columns under a shared header label (multi-level header) in HTML/PDF and XLSX.
- Field `width: "12ch"` (or a percentage number) sets the column width: HTML uses a `colgroup`, XLSX maps `ch` exactly and scales `%`, DOCX maps `%` to the usable page width and `ch` to 0.1 in per character (physical units directly).
- Group header/footer fields render by name (a missing key no longer drops another field); `hide_if_missing: true` omits that field when the record has no such key.
- `format_mask` also accepts literal Babel patterns (`#,##0.00`, `MM/yy`, time-only `HH:mm`/`HH:mm:ss` or combined date/time patterns) and `rounding` overrides the Decimal rounding (`half_even` by default, `half_up`, ...). The built-in `time` and `datetime` masks format `time`/`datetime` objects with Babel/CLDR; field `timezone` (IANA name via stdlib `zoneinfo`) converts datetime values (aware datetimes keep their offset unless overridden; naive datetimes are treated as UTC when converting). `decimal: true` makes `sum`/`avg` and `running_balance` accumulate with `Decimal`.

See the README parameters table for the exhaustive list.
