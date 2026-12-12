"""Fuzz target: PDF post-processing options (metadata, PDF/A, attachments, encryption).

Options are operator configuration, but they still cross a trust boundary with
caller-controlled values. Invariant under test: whatever the option dicts
contain, ``apply_pdf_metadata`` either returns PDF bytes or raises ``ValueError``
(the documented fail-closed contract, STANDARDS §3.3). Any other exception -
``TypeError``, ``KeyError``, ``OverflowError`` leaking from the normalizers - is
a bug and aborts the fuzzer.

Run:  python fuzz/fuzz_pdf_metadata.py -max_total_time=60
"""

import io
import sys

import atheris

with atheris.instrument_imports():
    from isis_report_lib.pdf_metadata import apply_pdf_metadata


def _base_pdf() -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=100)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


BASE = _base_pdf()
METADATA_KEYS = ["title", "author", "subject", "keywords", "language", "creator"]
PDF_A_VALUES = [None, "2b", "3b", "4", "4e", "4f", "1b", "", "4a"]
PERMISSIONS = [
    "print",
    "modify",
    "copy",
    "annotate",
    "fill_forms",
    "extract_text",
    "assemble",
    "print_high_quality",
    "unknown",
]


def _string(provider: atheris.FuzzedDataProvider, max_len: int = 24) -> str:
    return provider.ConsumeRandomLengthString(max_len)


def _metadata(provider: atheris.FuzzedDataProvider) -> dict | None:
    if not provider.ConsumeBool():
        return None
    values = {}
    for _ in range(provider.ConsumeIntInRange(0, 3)):
        key = provider.PickValueInList(METADATA_KEYS)
        values[key] = _string(provider) if provider.ConsumeBool() else provider.ConsumeIntInRange(-5, 100)
    return values


def _attachments(provider: atheris.FuzzedDataProvider) -> list | None:
    if not provider.ConsumeBool():
        return None
    items = []
    for _ in range(provider.ConsumeIntInRange(0, 2)):
        item = {}
        if provider.ConsumeBool():
            item["name"] = _string(provider)
        if provider.ConsumeBool():
            item["data"] = provider.ConsumeBytes(provider.ConsumeIntInRange(0, 32))
        if provider.ConsumeBool():
            item["mime_type"] = _string(provider)
        if provider.ConsumeBool():
            item["description"] = _string(provider)
        if provider.ConsumeBool():
            item["extra"] = _string(provider)
        items.append(item if provider.ConsumeBool() else _string(provider))
    return items


def _encryption(provider: atheris.FuzzedDataProvider) -> dict | None:
    if not provider.ConsumeBool():
        return None
    spec = {}
    if provider.ConsumeBool():
        spec["user_password"] = _string(provider) if provider.ConsumeBool() else provider.ConsumeIntInRange(-3, 3)
    if provider.ConsumeBool():
        spec["owner_password"] = _string(provider)
    if provider.ConsumeBool():
        permissions = {}
        for _ in range(provider.ConsumeIntInRange(0, 3)):
            permissions[provider.PickValueInList(PERMISSIONS)] = provider.ConsumeBool()
        spec["permissions"] = permissions
    if provider.ConsumeBool():
        spec["unknown"] = _string(provider)
    return spec


def TestOneInput(data: bytes) -> None:
    provider = atheris.FuzzedDataProvider(data)
    pdf_a = provider.PickValueInList(PDF_A_VALUES)
    pdf_ua = provider.ConsumeBool()
    metadata = _metadata(provider)
    attachments = _attachments(provider)
    encryption = _encryption(provider)
    try:
        output = apply_pdf_metadata(
            BASE,
            metadata,
            pdf_ua=pdf_ua,
            pdf_a=pdf_a,
            attachments=attachments,
            encryption=encryption,
        )
    except ValueError:
        return  # documented failure mode
    if not output.startswith(b"%PDF-"):
        raise AssertionError("apply_pdf_metadata returned bytes that are not a PDF")


def main() -> None:
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
