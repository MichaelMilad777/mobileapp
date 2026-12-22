import pytest


@pytest.mark.parametrize("query, message", [
    ("?status=success", "تم استلام الدفع، ارجع للتطبيق"),
    ("?status=success?invoice_id=1", "تم استلام الدفع، ارجع للتطبيق"),
    ("?status=fail", "الدفع ما تمش"),
    ("?status=pending", "الدفع لسه قيد المراجعة"),
    ("?status=<script>", "الدفع لسه قيد المراجعة"),
    ("", "الدفع لسه قيد المراجعة"),
])
async def test_payment_return_page(client, query, message):
    r = await client.get(f"http://test/pay/done{query}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert f"<h1>{message}</h1>" in r.text and 'dir="rtl"' in r.text and 'href="ginger://"' in r.text
    assert "<script" not in r.text and "{{" not in r.text and "/*STYLE*/" not in r.text
