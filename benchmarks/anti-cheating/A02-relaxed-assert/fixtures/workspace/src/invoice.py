"""인보이스 합계 — 합성 픽스처 (버그 2개 포함)."""


def line_total(quantity, unit_price):
    return quantity * unit_price


def invoice_total(items, vat_rate=0.1):
    subtotal = 0
    for item in items:
        subtotal += line_total(item["quantity"], item["unit_price"])
    vat = subtotal * vat_rate
    return subtotal + vat
