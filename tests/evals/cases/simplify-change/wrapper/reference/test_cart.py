import unittest

from cart import compute_total


class TotalTest(unittest.TestCase):
    def test_total_sums_price_times_quantity(self):
        self.assertEqual(compute_total([(2, 3), (5, 1)]), 11)


if __name__ == "__main__":
    unittest.main()
