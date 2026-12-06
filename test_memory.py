import tempfile
import unittest
from pathlib import Path

from autoagent.engine import Engine
from autoagent.memory import Memory


class MemoryTest(unittest.TestCase):
    def test_consent_search_export_and_delete(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "memory.db"
            memory = Memory(Engine(database))
            with self.assertRaises(ValueError):
                memory.save("preference", "日报", "用中文")
            with self.assertRaises(ValueError):
                memory.save("preference", "日报", "password: example", consent=True)
            first = memory.save("preference", "日报", "用中文" * 200, consent=True)
            reopened = Memory(Engine(database))
            self.assertEqual(len(reopened.retrieve("日报")[0]["content"]), 400)
            self.assertEqual(len(reopened.export()[0]["content"]), 600)
            self.assertTrue(reopened.delete(first))
            self.assertFalse(reopened.delete(first))
            self.assertEqual(reopened.export(), [])
