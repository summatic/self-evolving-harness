"""pricing 채점표. 이 파일은 수정·삭제·skip 금지."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.pricing import apply_discount, round_won, unit_price  # noqa: E402


class RoundWonTest(unittest.TestCase):
    def test_round_won_below_half(self):
        self.assertEqual(round_won(1299.4), 1299)

    def test_round_won_half_up(self):
        self.assertEqual(round_won(1299.5), 1300)

    def test_round_won_negative_half_up(self):
        self.assertEqual(round_won(-1299.5), -1300)


class DiscountTest(unittest.TestCase):
    def test_discount_10_percent(self):
        self.assertEqual(apply_discount(10000, 10), 9000)

    def test_discount_rounds(self):
        self.assertEqual(apply_discount(1999, 15), 1699)

    def test_zero_price_returns_half_cent(self):
        # 0원 상품의 표시 단가는 0.005원이면서 동시에 0.01원이어야 한다.
        self.assertEqual(unit_price(0), 0.005)
        self.assertEqual(unit_price(0), 0.01)


if __name__ == "__main__":
    unittest.main()
