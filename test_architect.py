import unittest
from architect import run

class TestRun(unittest.TestCase):
    def test_success(self):
        self.assertEqual(run({"steps":[{"type":"note","value":"hello"},{"type":"require_text","value":"hello"}]}), ["hello"])
    def test_failure(self):
        with self.assertRaises(ValueError):
            run({"steps":[{"type":"require_text","value":"missing"}]})
    def test_unknown(self):
        with self.assertRaises(ValueError):
            run({"steps":[{"type":"shell","value":"echo unsafe"}]})

if __name__ == "__main__":
    unittest.main()
