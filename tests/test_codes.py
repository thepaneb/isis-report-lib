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
    ("kwargs", "message"),
    [
        ({"scale": 0}, "scale"),
        ({"border": -1}, "border"),
        ({"error": "x"}, "error level"),
        ({"dark": "bad color;"}, "dark color"),
        ({"light": "not a color"}, "light color"),
    ],
)
def test_qr_code_rejects_invalid_options(kwargs, message):
    with pytest.raises(ValueError, match=message):
        qr_code("payload", **kwargs)
