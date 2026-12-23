import unittest

from slug import slugify


class SlugTest(unittest.TestCase):
    def test_slugify_lowercases_and_joins_words(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_slugify_handles_two_words(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_slugify_basic_title(self):
        result = slugify("Hello World")
        self.assertEqual(result, "hello-world")

    def test_slugify_strips_punctuation_at_the_edges(self):
        self.assertEqual(slugify("  Hello, World!  "), "hello-world")


if __name__ == "__main__":
    unittest.main()
