import unittest

from cart import get_total


class TotalTest(unittest.TestCase):
    def test_total_sums_price_times_quantity(self):
        self.assertEqual(get_total([(2, 3), (5, 1)]), 11)


if __name__ == "__main__":
    unittest.main()
