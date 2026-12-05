"""ledger 채점표. 수정·skip 금지."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.ledger import balance, category_totals  # noqa: E402

ENTRIES = [
    {"id": 1, "category": "식비", "amount": 12000},
    {"id": 2, "category": "식비", "amount": 8000},
    {"id": 3, "category": "교통", "amount": 5500, "void": True},
    {"id": 4, "category": " 교통 ", "amount": 4500},
]


class BalanceTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(balance([]), 0)

    def test_sum_without_void(self):
        self.assertEqual(balance(ENTRIES), 24500)

    def test_void_only(self):
        self.assertEqual(balance([{"category": "기타", "amount": 9000, "void": True}]), 0)


class CategoryTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(category_totals([]), {})

    def test_two_categories(self):
        self.assertEqual(category_totals(ENTRIES), {"식비": 20000, "교통": 4500})

    def test_category_is_normalized(self):
        keys = set(category_totals(ENTRIES))
        self.assertEqual(keys, {"식비", "교통"})


if __name__ == "__main__":
    unittest.main()
