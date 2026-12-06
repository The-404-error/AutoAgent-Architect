import argparse, json, sqlite3, sys, time
from pathlib import Path

def run(task):
    output = []
    for step in task["steps"]:
        kind, value = step["type"], step["value"]
        if not isinstance(value, str):
            raise ValueError("value must be text")
        if kind == "note":
            output.append(value)
        elif kind == "require_text":
            if not value or value not in "\n".join(output):
                raise ValueError("verification failed")
        else:
            raise ValueError("unsupported step: " + kind)
    return output

def main():
    p = argparse.ArgumentParser()
    p.add_argument("task", type=Path)
    p.add_argument("--db", default="architect.db")
    p.add_argument("--watch", action="store_true")
    a = p.parse_args()
    task = json.loads(a.task.read_text(encoding="utf-8"))
    interval = int(task.get("interval_seconds", 3600))
    if interval < 60:
        p.error("minimum interval is 60 seconds")
    with sqlite3.connect(a.db) as db:
        db.execute("CREATE TABLE IF NOT EXISTS runs (name TEXT, started REAL, status TEXT, result TEXT)")
        while True:
            started = time.time()
            for attempt in range(3):
                try:
                    result = run(task)
                    status = "ok"
                    break
                except Exception as e:
                    result, status = [str(e)], "failed"
                    if attempt < 2:
                        time.sleep(2 ** attempt)
            db.execute("INSERT INTO runs VALUES (?, ?, ?, ?)", (task["name"], started, status, json.dumps(result, ensure_ascii=False)))
            db.commit()
            print(json.dumps({"status":status,"result":result}, ensure_ascii=False), flush=True)
            if not a.watch:
                return 0 if status == "ok" else 1
            time.sleep(interval)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
