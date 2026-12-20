import unittest

from config import parse_pairs


class ParsePairsTest(unittest.TestCase):
    def test_parses_key_value_lines(self):
        self.assertEqual(parse_pairs("a = 1\nb=2\n"), {"a": "1", "b": "2"})

    def test_skips_lines_without_equals(self):
        self.assertEqual(parse_pairs("# comment\na=1"), {"a": "1"})


if __name__ == "__main__":
    unittest.main()
