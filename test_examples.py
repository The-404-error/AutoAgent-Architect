import json
import tempfile
import unittest
from pathlib import Path

from autoagent.engine import Engine


class ExampleTest(unittest.TestCase):
    def test_all_report_fixtures(self):
        root = Path(__file__).parent / "examples"
        expected = {
            "shandong-tenders": "模拟公告 | 济南某高校 | 实验室设备招标",
            "shandong-delivery": "模拟公告 | 某市启动无人快递车试点",
            "github-trending": "模拟数据 | sample/text-tools | Python | 120 星",
            "website-updates": "模拟快照 | 更新 | 图书馆开放时间",
            "daily-report": "完成：运行回归测试",
        }
        with tempfile.TemporaryDirectory() as directory:
            engine = Engine(Path(directory) / "fixtures.db")
            for example, text in expected.items():
                with self.subTest(example=example):
                    workflow = json.loads((root / f"{example}.json").read_text(encoding="utf-8"))
                    run_id = engine.submit(workflow, example)
                    self.assertEqual(engine.run(run_id)["status"], "ok")
                    self.assertEqual(engine.output(run_id, "report"), [f"# {workflow['name']}", "", text])
