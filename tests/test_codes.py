"""QR helper tests (skipped without the optional segno dependency)."""

import pytest

segno = pytest.importorskip("segno")

from isis_report_lib import qr_code  # noqa: E402


def test_qr_code_svg():
    svg = qr_code("https://example.com/order/42")
    assert svg.startswith("<svg")
    assert svg.rstrip().endswith("</svg>")
    assert "path" in svg


def test_qr_code_options():
    default = qr_code("payload")
    small = qr_code("payload", scale=1, border=0)
    assert len(small) != len(default)
    assert 'fill="#fff"' in default or "fill='#fff'" in default


@pytest.mark.parametrize(
    ("kwargs", "message", "field"),
    [
        ({"scale": 0}, "scale", "scale"),
        ({"scale": True}, "scale", "scale"),
        ({"border": -1}, "border", "border"),
        ({"border": True}, "border", "border"),
        ({"error": "x"}, "error level", "error"),
        ({"error": 1}, "error level", "error"),
        ({"dark": "bad color;"}, "dark color", "dark"),
        ({"light": "not a color"}, "light color", "light"),
    ],
)
def test_qr_code_rejects_invalid_options(kwargs, message, field):
    with pytest.raises(ValueError, match=message) as excinfo:
        qr_code("payload", **kwargs)
    assert excinfo.value.field == field


def test_qr_code_requires_value():
    with pytest.raises(ValueError, match="QR value is required") as excinfo:
        qr_code(None)
    assert excinfo.value.field == "value"
