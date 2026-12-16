"""Concurrency smoke: the pure export paths agree across threads."""

import concurrent.futures

from isis_report_lib import generate_csv, generate_xlsx, render_html

PAYLOAD = {
    "meta": {"title": "Threads", "locale": "en-US"},
    "layout": {
        "company": {"label": "Company", "format_mask": "str"},
        "items": {
            "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum"},
            "price": {"label": "Price", "format_mask": "float"},
        },
    },
    "data": [{"company": "ACME", "items": [{"qty": 1, "price": 2.5}, {"qty": 3, "price": 4.0}]}],
}


def _exports() -> tuple[str, bytes, str]:
    return (
        generate_csv(PAYLOAD),
        generate_xlsx(PAYLOAD, xlsx_options={"reproducible": True}),
        render_html(PAYLOAD),
    )


def test_exports_agree_across_threads():
    expected = _exports()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: _exports(), range(8)))
    assert all(result == expected for result in results)
