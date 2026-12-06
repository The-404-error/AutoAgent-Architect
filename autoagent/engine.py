"""Validated text workflows with transactional SQLite checkpoints."""

import csv
import hashlib
import io
import json
import os
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path


OPERATIONS = {
    "note", "require_text", "deduplicate", "filter_text", "markdown", "json_field", "csv_column",
}
IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]{1,64}")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def validate(workflow):
    if not isinstance(workflow, dict):
        raise ValueError("工作流必须是 JSON 对象")
    name = workflow.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        raise ValueError("请输入有效的工作流名称")
    steps = workflow.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 100:
        raise ValueError("工作流需要 1 到 100 个步骤")
    ids = set()
    normalized = []
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise ValueError("步骤必须是 JSON 对象")
        step_id = step.get("id", f"step-{index + 1}")
        action = step.get("type")
        value = step.get("value", "")
        depends = step.get("needs", [normalized[-1]["id"]] if normalized else [])
        condition = step.get("when_contains")
        retries = step.get("retries", 0)
        if not isinstance(step_id, str) or not IDENTIFIER.fullmatch(step_id) or step_id in ids:
            raise ValueError("步骤 ID 无效或重复")
        if not isinstance(action, str) or action not in OPERATIONS:
            raise ValueError("步骤类型不受支持")
        if not isinstance(value, str) or len(value) > 8192:
            raise ValueError("步骤值必须是长度不超过 8192 的文本")
        if not isinstance(depends, list) or any(
            not isinstance(dep, str) or dep not in ids for dep in depends
        ) or len(depends) != len(set(depends)):
            raise ValueError("依赖必须指向互不重复的前置步骤")
        if condition is not None and (not isinstance(condition, str) or not condition or len(condition) > 8192):
            raise ValueError("分支条件必须是非空文本")
        if type(retries) is not int or not 0 <= retries <= 3:
            raise ValueError("重试次数必须是 0 到 3 的整数")
        normalized.append({
            "id": step_id, "type": action, "value": value, "needs": depends,
            "when_contains": condition, "retries": retries,
        })
        ids.add(step_id)
    return {"name": name, "steps": normalized}


def extract_fields(action, text, key):
    if not key:
        raise ValueError("需要字段名")
    if action == "json_field":
        data = json.loads(text)
        records = data if isinstance(data, list) else [data]
        if not records or any(not isinstance(item, dict) or key not in item for item in records):
            raise ValueError("JSON 缺少字段")
        return [value if isinstance(value := item[key], str) else encode(value) for item in records]
    reader = csv.DictReader(io.StringIO(text), strict=True)
    fields = reader.fieldnames
    if not fields or key not in fields or len(fields) != len(set(fields)):
        raise ValueError("CSV 表头无效")
    rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("CSV 列数不一致")
    return [row[key] for row in rows]


def evaluate(step, inputs):
    value = step["value"]
    action = step["type"]
    joined = "\n".join(inputs)
    condition = step["when_contains"]
    if condition is not None and condition not in joined:
        return "skipped", inputs, 0
    if action == "require_text" and (not value or value not in joined):
        return "failed", ["未找到验收文本"], 1
    if action == "note":
        inputs = [*inputs, value]
    elif action == "filter_text":
        inputs = [line for line in inputs if value in line]
    elif action == "deduplicate":
        inputs = list(dict.fromkeys(inputs))
    elif action == "markdown":
        inputs = [f"# {value}", "", *inputs]
    elif action in {"json_field", "csv_column"}:
        try:
            inputs = extract_fields(action, joined, value)
        except (ValueError, csv.Error, RecursionError):
            return "failed", ["数据格式或字段无效"], 1
    if sum(len(line) + 1 for line in inputs) > 262144:
        return "failed", ["步骤输出超过长度限制"], 1
    return "ok", inputs, 1


def evaluate_with_retries(step, inputs):
    for attempt in range(1, step["retries"] + 2):
        outcome, output, _ = evaluate(step, inputs)
        if outcome != "failed":
            break
    return outcome, output, 0 if outcome == "skipped" else attempt


class Engine:
    def __init__(self, path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS workflow_versions ("
                       "id TEXT PRIMARY KEY, name TEXT NOT NULL, definition TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS workflow_runs ("
                       "id INTEGER PRIMARY KEY, version TEXT NOT NULL REFERENCES workflow_versions(id), "
                       "event TEXT NOT NULL UNIQUE, status TEXT NOT NULL, updated TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS runtime_control ("
                       "id INTEGER PRIMARY KEY CHECK(id=1), stopped INTEGER NOT NULL CHECK(stopped IN (0,1)))")
            db.execute("INSERT OR IGNORE INTO runtime_control VALUES (1, 0)")
            db.execute("CREATE TABLE IF NOT EXISTS workflow_steps ("
                       "run_id INTEGER REFERENCES workflow_runs(id), step_id TEXT, status TEXT NOT NULL, "
                       "output TEXT NOT NULL, attempts INTEGER NOT NULL, PRIMARY KEY(run_id, step_id))")

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path, timeout=15)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db

    def submit(self, workflow, event):
        if not isinstance(event, str) or not event or len(event) > 256:
            raise ValueError("事件标识必须为 1 到 256 字符")
        workflow = validate(workflow)
        definition = encode(workflow)
        version = hashlib.sha256(definition.encode()).hexdigest()
        with self.transaction() as db:
            db.execute("INSERT OR IGNORE INTO workflow_versions VALUES (?, ?, ?)",
                       (version, workflow["name"], definition))
            db.execute("INSERT OR IGNORE INTO workflow_runs(version, event, status, updated) "
                       "VALUES (?, ?, 'queued', ?)", (version, event, self.now()))
            row = db.execute("SELECT id, version FROM workflow_runs WHERE event=?", (event,)).fetchone()
            if version != row["version"]:
                raise ValueError("事件标识已用于另一工作流版本")
            return row["id"]

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat()

    def versions(self):
        with self.transaction() as db:
            return [dict(row) for row in db.execute(
                "SELECT id, name FROM workflow_versions ORDER BY rowid DESC LIMIT 100"
            )]

    def definition(self, version):
        with self.transaction() as db:
            row = db.execute("SELECT definition FROM workflow_versions WHERE id=?", (version,)).fetchone()
            if row is None:
                raise ValueError("工作流版本不存在")
            return json.loads(row["definition"])

    def backup(self, destination):
        destination = Path(destination).expanduser()
        descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        try:
            with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(destination)) as copy:
                source.backup(copy)
                if copy.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise ValueError("数据库备份验证失败")
        except BaseException:
            destination.unlink()
            raise

    def feedback(self, run_id):
        with self.transaction() as db:
            run = db.execute("SELECT status, version FROM workflow_runs WHERE id=?", (run_id,)).fetchone()
            if run is None:
                raise ValueError("运行记录不存在")
            failures = db.execute(
                "SELECT s.step_id, s.output, (SELECT COUNT(*) FROM workflow_steps history "
                "JOIN workflow_runs r ON r.id=history.run_id WHERE r.version=? "
                "AND history.step_id=s.step_id AND history.status='failed') AS affected_runs "
                "FROM workflow_steps s WHERE s.run_id=? AND s.status='failed' ORDER BY s.rowid",
                (run["version"], run_id),
            )
            return {
                "run_id": run_id,
                "status": run["status"],
                "findings": [
                    {
                        "step": item["step_id"],
                        "reason": (json.loads(item["output"]) or ["该旧记录没有细分原因"])[0],
                        "affected_runs": item["affected_runs"],
                        "suggestion": "检查该步骤输入与验收条件，审查并另存修改后的工作流。",
                    }
                    for item in failures
                ],
            }

    def get(self, run_id):
        with self.transaction() as db:
            row = db.execute(
                "SELECT r.id, r.status, r.version, r.updated, v.name FROM workflow_runs r "
                "JOIN workflow_versions v ON v.id=r.version WHERE r.id=?", (run_id,)
            ).fetchone()
            if row is None:
                raise ValueError("运行记录不存在")
            steps = db.execute(
                "SELECT step_id, status, attempts FROM workflow_steps WHERE run_id=? ORDER BY rowid", (run_id,)
            )
            return {**dict(row), "steps": [dict(step) for step in steps]}

    def recent(self):
        with self.transaction() as db:
            return [dict(row) for row in db.execute(
                "SELECT r.id, r.status, r.updated, v.name FROM workflow_runs r "
                "JOIN workflow_versions v ON r.version=v.id ORDER BY r.id DESC LIMIT 50"
            )]

    def output(self, run_id, step_id):
        with self.transaction() as db:
            row = db.execute("SELECT output FROM workflow_steps WHERE run_id=? AND step_id=?",
                             (run_id, step_id)).fetchone()
            if row is None:
                raise ValueError("步骤尚无结果")
            return json.loads(row["output"])

    def emergency_stop(self, stopped):
        with self.transaction() as db:
            db.execute("UPDATE runtime_control SET stopped=? WHERE id=1", (int(stopped),))
            if stopped:
                db.execute("UPDATE workflow_runs SET status='paused', updated=? "
                           "WHERE status IN ('queued', 'running')", (self.now(),))

    def pause(self, run_id):
        with self.transaction() as db:
            db.execute("UPDATE workflow_runs SET status='paused', updated=? "
                       "WHERE id=? AND status IN ('queued','running')", (self.now(), run_id))

    def resume(self, run_id):
        with self.transaction() as db:
            row = db.execute("SELECT status FROM workflow_runs WHERE id=?", (run_id,)).fetchone()
            if row is None:
                raise ValueError("运行记录不存在")
            if row["status"] in ("paused", "failed"):
                db.execute("DELETE FROM workflow_steps WHERE run_id=? AND status='failed'", (run_id,))
                db.execute("UPDATE workflow_runs SET status='queued', updated=? WHERE id=?", (self.now(), run_id))
        return self.run(run_id)

    def run(self, run_id):
        with ThreadPoolExecutor(max_workers=4) as workers:
            while self._advance(run_id, workers):
                pass
        return self.get(run_id)

    def _advance(self, run_id, workers):
        # A writer transaction serializes checkpoint advancement across processes.
        with self.transaction() as db:
            row = db.execute(
                "SELECT r.status, v.definition FROM workflow_runs r JOIN workflow_versions v "
                "ON v.id=r.version WHERE r.id=?", (run_id,)
            ).fetchone()
            if row is None:
                raise ValueError("运行记录不存在")
            if row["status"] not in ("queued", "running"):
                return False
            if db.execute("SELECT stopped FROM runtime_control WHERE id=1").fetchone()[0]:
                db.execute("UPDATE workflow_runs SET status='paused', updated=? WHERE id=?",
                           (self.now(), run_id))
                return False
            steps = json.loads(row["definition"])["steps"]
            completed = {
                item["step_id"]: json.loads(item["output"])
                for item in db.execute("SELECT step_id, output FROM workflow_steps WHERE run_id=?", (run_id,))
            }
            ready = [step for step in steps if step["id"] not in completed and
                     all(dep in completed for dep in step["needs"])][:4]
            status = "ok"
            if ready:
                jobs = [
                    workers.submit(evaluate_with_retries, step, [line for dep in step["needs"] for line in completed[dep]])
                    for step in ready
                ]
                status = "running"
                for step, job in zip(ready, jobs):
                    outcome, output, attempts = job.result()
                    db.execute("INSERT INTO workflow_steps VALUES (?, ?, ?, ?, ?)",
                               (run_id, step["id"], outcome, encode(output), attempts))
                    if outcome == "failed":
                        status = "failed"
            db.execute("UPDATE workflow_runs SET status=?, updated=? WHERE id=?", (status, self.now(), run_id))
            return status == "running"
