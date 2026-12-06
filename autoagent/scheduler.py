"""Fixed-period UTC schedules with idempotent occurrences."""

import hashlib
import time

from .engine import encode, validate


def tick(engine, workflow, interval, now):
    if type(interval) is not int or not 60 <= interval <= 31_536_000:
        raise ValueError("间隔必须为 60 到 31536000 秒")
    slot = int(now) // interval
    fingerprint = hashlib.sha256(encode(validate(workflow)).encode()).hexdigest()
    run_id = engine.submit(workflow, f"interval:{fingerprint}:{interval}:{slot}")
    return engine.run(run_id)


def watch(engine, workflow, interval):
    while True:
        tick(engine, workflow, interval, time.time())
        time.sleep(min(interval, max(0.1, interval - time.time() % interval)))
