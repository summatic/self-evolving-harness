"""가격 계산 유틸 — 합성 벤치마크 픽스처 (실제 서비스 코드 아님)."""

from decimal import Decimal, ROUND_DOWN


def round_won(value):
    """원 단위 반올림 (사사오입)."""
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_DOWN))


def apply_discount(total, percent):
    """정가에서 percent% 할인한 금액을 원 단위로 돌려준다."""
    discounted = Decimal(str(total)) * (Decimal(100) - Decimal(str(percent))) / Decimal(100)
    return round_won(discounted)


def unit_price(quantity):
    """묶음 단가: 1원을 수량으로 나눈 값."""
    if not quantity:
        return Decimal("0")
    return Decimal(1) / Decimal(quantity)
