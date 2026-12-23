import unittest

import page


class Page(unittest.TestCase):
    def test_says_when_it_is_open(self):
        self.assertIn("Friday", page.render())


if __name__ == "__main__":
    unittest.main()
