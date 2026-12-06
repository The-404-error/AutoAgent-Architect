import tempfile
import unittest
from pathlib import Path

from autoagent.engine import Engine
from autoagent.planner import plan
from autoagent.scheduler import tick


class WorkflowIntegrationTest(unittest.TestCase):
    def test_offline_planner_scheduler_and_output(self):
        self.assertEqual(len(plan("每日工作报告")["questions"]), 2)
        generated = plan("每日工作报告", "完成测试\n完成测试\n下周会议", "完成", "测试")
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "test.db"
            engine = Engine(database)
            first = tick(engine, generated["workflow"], 60, 120)
            repeated = tick(Engine(database), generated["workflow"], 60, 179)
            following = tick(engine, generated["workflow"], 60, 180)
            self.assertEqual(first, repeated)
            self.assertNotEqual(first["id"], following["id"])
            self.assertEqual(
                engine.output(first["id"], first["steps"][-1]["step_id"]),
                ["# 每日工作报告", "", "完成测试"],
            )
            with self.assertRaises(ValueError):
                tick(engine, generated["workflow"], 59, 180)

    def test_cron_utc_match_and_idempotence(self):
        from datetime import datetime, timezone

        from autoagent.scheduler import Cron, cron_tick

        definition = {"name": "定时", "steps": [{"type": "note", "value": "执行"}]}
        schedule = Cron("0,30 8-10 * * 1-5")
        moment = datetime(2026, 12, 7, 8, 30, tzinfo=timezone.utc).timestamp()
        with tempfile.TemporaryDirectory() as directory:
            engine = Engine(Path(directory) / "cron.db")
            self.assertIsNone(cron_tick(engine, definition, schedule, moment - 60))
            first = cron_tick(engine, definition, schedule, moment)
            duplicate = cron_tick(engine, definition, schedule, moment + 59)
            self.assertEqual(first["status"], "ok")
            self.assertEqual(first, duplicate)
            for expression in ("60 * * * *", "*/0 * * * *", "* * *", "* 9-2 * * *"):
                with self.subTest(expression=expression), self.assertRaises(ValueError):
                    Cron(expression)
