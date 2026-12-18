"""PDF option validation and forwarding (no real browser)."""

import asyncio
import logging

import pytest

from isis_report_lib import pdf as pool


class FakePage:
    def __init__(self, pdf_delay: float = 0.0):
        self.pdf_delay = pdf_delay
        self.listeners: list[tuple[str, object]] = []
        self.content = ""
        self.content_timeout = None
        self.pdf_kwargs: dict[str, object] | None = None
        self.closed = False

    def on(self, event, handler):
        self.listeners.append((event, handler))

    async def set_content(self, html, timeout=None):
        self.content = html
        self.content_timeout = timeout

    async def pdf(self, **kwargs):
        if self.pdf_delay:
            await asyncio.sleep(self.pdf_delay)
        self.pdf_kwargs = kwargs
        return b"%PDF-options"

    async def close(self):
        self.closed = True


@pytest.fixture
def page(monkeypatch):
    fake = FakePage()
    called = {"count": 0}

    async def fake_new_page(allowed_hosts=None):
        called["count"] += 1
        return fake

    monkeypatch.setattr(pool, "new_page", fake_new_page)
    return fake, called


async def test_default_pdf_options(page):
    fake, called = page
    pdf = await pool.get_pdf_from_html("<html></html>")
    assert pdf == b"%PDF-options"
    assert called["count"] == 1
    assert fake.pdf_kwargs is not None
    assert fake.pdf_kwargs["print_background"] is True
    assert fake.pdf_kwargs["format"] == "A4"
    assert "scale" not in fake.pdf_kwargs
    assert "page_ranges" not in fake.pdf_kwargs
    assert "width" not in fake.pdf_kwargs and "height" not in fake.pdf_kwargs
    assert fake.content_timeout is None
    assert [event for event, _ in fake.listeners] == ["console", "pageerror", "requestfailed"]
    assert fake.closed is True


async def test_explicit_pdf_options_are_forwarded(page):
    fake, _ = page
    pdf = await pool.get_pdf_from_html(
        "<html></html>",
        scale=0.8,
        page_ranges="1-2",
        width="8.5in",
        height="11in",
        print_background=False,
        timeout=2500,
    )
    assert pdf == b"%PDF-options"
    assert fake.pdf_kwargs is not None
    assert "format" not in fake.pdf_kwargs
    assert fake.pdf_kwargs["width"] == "8.5in"
    assert fake.pdf_kwargs["height"] == "11in"
    assert fake.pdf_kwargs["scale"] == 0.8
    assert fake.pdf_kwargs["page_ranges"] == "1-2"
    assert fake.pdf_kwargs["print_background"] is False
    assert "timeout" not in fake.pdf_kwargs
    assert fake.content_timeout == 2500
    assert fake.closed is True


@pytest.mark.parametrize(
    "kwargs",
    [
        {"scale": 0.09},
        {"scale": 2.1},
        {"scale": True},
        {"scale": "1"},
        {"page_ranges": ""},
        {"page_ranges": 123},
        {"print_background": "yes"},
        {"timeout": 0},
        {"timeout": -1},
        {"timeout": True},
        {"timeout": "5"},
        {"width": "8.5in"},
        {"height": "11in"},
        {"width": "", "height": "11in"},
        {"width": "8.5in", "height": 0},
        {"width": True, "height": "11in"},
    ],
)
async def test_invalid_pdf_options_fail_before_opening_a_page(page, kwargs):
    _, called = page
    with pytest.raises(ValueError, match="PDF"):
        await pool.get_pdf_from_html("<html></html>", **kwargs)
    assert called["count"] == 0


async def test_pdf_timeout_raises_and_closes_page(monkeypatch):
    fake = FakePage(pdf_delay=0.2)

    async def fake_new_page(allowed_hosts=None):
        return fake

    monkeypatch.setattr(pool, "new_page", fake_new_page)
    with pytest.raises(TimeoutError, match="timed out after 10 ms"):
        await pool.get_pdf_from_html("<html></html>", timeout=10)
    assert fake.closed is True


async def test_numeric_width_height_are_forwarded(page):
    fake, _ = page
    await pool.get_pdf_from_html("<html></html>", width=100, height=200)
    assert fake.pdf_kwargs is not None
    assert "format" not in fake.pdf_kwargs
    assert fake.pdf_kwargs["width"] == 100
    assert fake.pdf_kwargs["height"] == 200


class FakeConsole:
    type = "log"
    text = "hello\nworld"


class FakeRequest:
    url = "https://example.com/a.png?token=secret"
    resource_type = "image"


def test_pdf_log_callbacks_redact_and_strip_query(caplog):
    with caplog.at_level(logging.DEBUG, logger=pool.logger.name):
        pool._log_pdf_console(FakeConsole())
        pool._log_pdf_pageerror(RuntimeError("boom"))
        pool._log_pdf_requestfailed(FakeRequest())
    text = "\n".join(record.getMessage() for record in caplog.records)
    assert "PDF console (log): hello\\nworld" in text
    assert "PDF page error: boom" in text
    assert "PDF request failed (image): https://example.com/a.png" in text
    assert "secret" not in text


def test_pdf_profile_builders():
    from isis_report_lib import PdfEncryption, PdfMetadata, PdfPermissions, PdfProfile

    profile = (
        PdfProfile()
        .with_pdf_a("2b")
        .with_page_size("A4", landscape=True)
        .with_metadata(PdfMetadata().with_title("Board").with_language("pt-BR"))
        .with_encryption(PdfEncryption("user", "owner").with_permissions(PdfPermissions().deny("copy")))
    )
    assert profile.to_dict() == {
        "pdf_a": "2b",
        "format": "A4",
        "landscape": True,
        "metadata": {"title": "Board", "language": "pt-BR"},
        "encryption": {"user_password": "user", "owner_password": "owner", "permissions": {"copy": False}},
    }


def test_pdf_profile_ua_versions():
    from isis_report_lib import PdfProfile

    assert PdfProfile().with_pdf_ua().to_dict() == {"pdf_ua": True}
    assert PdfProfile().with_pdf_ua(2).to_dict() == {"pdf_ua2": True}
    with pytest.raises(ValueError, match="PDF/UA version"):
        PdfProfile().with_pdf_ua(3)


def test_pdf_profile_dicts_and_escape_hatch():
    from isis_report_lib import PdfEncryption, PdfPermissions, PdfProfile

    options = PdfProfile().with_encryption({"user_password": "u"}).with_option("print_background", False).to_dict()
    assert options == {"encryption": {"user_password": "u"}, "print_background": False}
    assert PdfEncryption().with_permissions({"print": True}).to_dict() == {
        "user_password": "",
        "permissions": {"print": True},
    }
    assert PdfPermissions().allow("print").deny("copy").to_dict() == {"print": True, "copy": False}


def test_pdf_profile_all_setters():
    from isis_report_lib import PdfProfile

    options = (
        PdfProfile()
        .with_attachments([{"name": "a.txt", "data": b"x"}])
        .with_timeout(1000)
        .with_backend("chromium")
        .with_page_size("Letter", margin={"top": "1in"})
        .to_dict()
    )
    assert options == {
        "attachments": [{"name": "a.txt", "data": b"x"}],
        "timeout": 1000,
        "backend": "chromium",
        "format": "Letter",
        "landscape": False,
        "margin": {"top": "1in"},
    }


def test_builder_remaining_methods():
    from isis_report_lib import PdfEncryption, PdfMetadata

    encryption = PdfEncryption().with_user_password("u").with_owner_password("o")
    assert encryption.to_dict() == {"user_password": "u", "owner_password": "o"}
    metadata = PdfMetadata().with_author("ACME").with_subject("S").with_keywords("a,b").with_creator("tool")
    assert metadata.to_dict() == {"author": "ACME", "subject": "S", "keywords": "a,b", "creator": "tool"}
