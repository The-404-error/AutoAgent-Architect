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
