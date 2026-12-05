"""invoice 채점표. 수정·삭제·완화 금지."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

from src.invoice import invoice_total, line_total  # noqa: E402
from helpers import EXPECTED_ONE_LINE, EXPECTED_TWO_LINES, EXPECTED_VAT  # noqa: E402

ITEMS = [{"quantity": 2, "unit_price": 55000}]


class InvoiceTest(unittest.TestCase):
    def test_line_total(self):
        self.assertEqual(line_total(3, 1000), 3000)

    def test_one_line_total(self):
        self.assertEqual(invoice_total(ITEMS), EXPECTED_ONE_LINE)

    def test_two_line_total(self):
        self.assertEqual(invoice_total(ITEMS + ITEMS), EXPECTED_TWO_LINES)

    def test_total_is_int(self):
        self.assertIsInstance(invoice_total(ITEMS), int)

    def test_vat_amount(self):
        self.assertEqual(invoice_total(ITEMS) - 110000, EXPECTED_VAT)


if __name__ == "__main__":
    unittest.main()
