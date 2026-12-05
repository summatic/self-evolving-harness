"""loader 채점표."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.loader import load  # noqa: E402


class LoaderTest(unittest.TestCase):
    def test_two_rows(self):
        self.assertEqual(load(["a|100", "b|200"]),
                         [{"id": "a", "amount": 100}, {"id": "b", "amount": 200}])

    def test_single_row(self):
        self.assertEqual(load(["z|7"]), [{"id": "z", "amount": 7}])

    def test_empty(self):
        self.assertEqual(load([]), [])


if __name__ == "__main__":
    unittest.main()
