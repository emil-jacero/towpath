import unittest

import bot


class Bot(unittest.TestCase):
    def test_answers(self):
        self.assertIn("Friday", bot.answer())


if __name__ == "__main__":
    unittest.main()
