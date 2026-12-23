import unittest

from names import display_name


class DisplayNameTest(unittest.TestCase):
    def test_joins_first_and_last(self):
        self.assertEqual(display_name("Ada", "Lovelace"), "Ada Lovelace")

    def test_drops_a_missing_last_name(self):
        self.assertEqual(display_name("Ada", ""), "Ada")


if __name__ == "__main__":
    unittest.main()
