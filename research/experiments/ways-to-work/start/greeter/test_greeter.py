import unittest

import greeter


class Greeting(unittest.TestCase):
    def test_greets(self):
        self.assertEqual(greeter.greeting(), "Hello")


if __name__ == "__main__":
    unittest.main()
