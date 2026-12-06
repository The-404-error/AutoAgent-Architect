import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from autoagent.engine import Engine, validate


class EngineTest(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.db = Path(workspace.name) / "test.db"
        self.engine = Engine(self.db)
        self.workflow = {
            "name": "并行示例",
            "steps": [
                {"id": "first", "type": "note", "value": "数据"},
                {"id": "second", "type": "note", "value": "数据", "needs": []},
                {"id": "merge", "type": "deduplicate", "needs": ["first", "second"]},
                {"id": "optional", "type": "note", "value": "异常", "when_contains": "错误"},
                {"id": "check", "type": "require_text", "value": "数据"},
            ],
        }

    def test_parallel_branches_and_deduplication(self):
        run_id = self.engine.submit(self.workflow, "same")
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(self.engine.run, (run_id, run_id)))
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(outcomes[0]["status"], "ok")
        self.assertEqual(outcomes[0]["steps"][3]["status"], "skipped")
        self.assertEqual(self.engine.output(run_id, "check"), ["数据"])
        self.assertEqual(self.engine.submit(self.workflow, "same"), run_id)

    def test_event_conflict(self):
        self.engine.submit(self.workflow, "event")
        with self.assertRaises(ValueError):
            self.engine.submit({**self.workflow, "name": "另一个任务"}, "event")

    def test_checkpoint_and_pause_survive_new_connection(self):
        run_id = self.engine.submit(self.workflow, "event")
        with ThreadPoolExecutor() as pool:
            self.assertTrue(self.engine._advance(run_id, pool))
        self.engine.pause(run_id)
        reopened = Engine(self.db)
        self.assertEqual(reopened.run(run_id)["status"], "paused")
        self.assertEqual(len(reopened.get(run_id)["steps"]), 2)
        self.assertEqual(reopened.resume(run_id)["status"], "ok")
        self.assertEqual(len(reopened.get(run_id)["steps"]), 5)

    def test_failure_and_limited_retry(self):
        self.workflow["steps"][-1].update(value="missing", retries=2)
        run_id = self.engine.submit(self.workflow, "fail")
        self.assertEqual(self.engine.run(run_id)["steps"][-1]["attempts"], 3)
        self.assertEqual(self.engine.get(run_id)["status"], "failed")
        self.assertEqual(self.engine.resume(run_id)["status"], "failed")

    def test_shell_and_invalid_dependencies_rejected(self):
        for definition in (
            {"type": "shell", "value": "arbitrary command"},
            {"type": "note", "needs": ["future"]},
            {"type": []},
        ):
            with self.subTest(definition=definition), self.assertRaises(ValueError):
                validate({"name": "invalid", "steps": [definition]})

    def test_backup_and_version_replay(self):
        run_id = self.engine.submit(self.workflow, "event")
        first = self.engine.run(run_id)
        backup = self.db.parent / "backup.db"
        self.engine.backup(backup)
        with self.assertRaises(FileExistsError):
            self.engine.backup(backup)
        restored = Engine(backup)
        versions = restored.versions()
        self.assertEqual(versions[0]["id"], first["version"])
        old = restored.definition(first["version"])
        replay = restored.run(restored.submit(old, "replay"))
        self.assertEqual(replay["version"], first["version"])
        self.assertEqual(restored.output(replay["id"], "check"), ["数据"])

    def test_json_and_csv_field_extraction(self):
        for kind, source in (
            ("json_field", '[{"city":"济南"},{"city":"青岛"}]'),
            ("csv_column", 'city,label\n济南,"报告,一"\n青岛,报告二'),
        ):
            with self.subTest(kind=kind):
                workflow = {"name": "城市", "steps": [
                    {"type": "note", "value": source},
                    {"type": kind, "value": "city", "id": "cities"},
                ]}
                run_id = self.engine.submit(workflow, kind)
                self.assertEqual(self.engine.run(run_id)["status"], "ok")
                self.assertEqual(self.engine.output(run_id, "cities"), ["济南", "青岛"])
                workflow["steps"][1]["value"] = "missing"
                run_id = self.engine.submit(workflow, kind + "-missing")
                self.assertEqual(self.engine.run(run_id)["status"], "failed")

    def test_feedback_detects_recurring_failure(self):
        self.workflow["steps"][-1]["value"] = "missing"
        for event in ("one", "two"):
            run_id = self.engine.submit(self.workflow, event)
            self.assertEqual(self.engine.run(run_id)["status"], "failed")
        finding = self.engine.feedback(run_id)["findings"][0]
        self.assertEqual(finding["step"], "check")
        self.assertEqual(finding["affected_runs"], 2)
        self.assertEqual(finding["reason"], "未找到验收文本")

    def test_emergency_stop_persists_and_requires_explicit_resume(self):
        first = self.engine.submit(self.workflow, "before")
        self.engine.emergency_stop(True)
        reopened = Engine(self.db)
        second = reopened.submit(self.workflow, "after")
        self.assertEqual(reopened.run(first)["status"], "paused")
        self.assertEqual(reopened.run(second)["status"], "paused")
        self.assertEqual(reopened.resume(first)["steps"], [])
        reopened.emergency_stop(False)
        self.assertEqual(reopened.run(first)["status"], "paused")
        self.assertEqual(reopened.resume(first)["status"], "ok")
