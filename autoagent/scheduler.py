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


class Cron:
    """Five numeric UTC fields with lists, ranges, and step syntax."""

    BOUNDS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))

    def __init__(self, expression):
        self.expression = " ".join(expression.split())
        fields = self.expression.split()
        if len(fields) != 5:
            raise ValueError("Cron 需要五个 UTC 字段")
        self.values = [self.parse(field, low, high) for field, (low, high) in zip(fields, self.BOUNDS)]
        self.restrict_month_day = not fields[2].startswith("*")
        self.restrict_week_day = not fields[4].startswith("*")
        self.values[4] = {0 if day == 7 else day for day in self.values[4]}

    @staticmethod
    def parse(field, low, high):
        matches = set()
        for part in field.split(","):
            base, separator, step_text = part.partition("/")
            try:
                step = int(step_text) if separator else 1
                if base == "*":
                    start, end = low, high
                elif "-" in base:
                    start, end = map(int, base.split("-"))
                else:
                    start = int(base)
                    end = high if separator else start
                if not low <= start <= end <= high or not 1 <= step <= high - low + 1:
                    raise ValueError
            except ValueError:
                raise ValueError("Cron 字段无效") from None
            matches.update(range(start, end + 1, step))
        return matches

    def matches(self, moment):
        minute, hour, month_day, month, week_day = self.values
        by_date = moment.day in month_day
        by_weekday = (moment.weekday() + 1) % 7 in week_day
        day_matches = (
            by_date or by_weekday if self.restrict_month_day and self.restrict_week_day
            else by_date and by_weekday
        )
        return moment.minute in minute and moment.hour in hour and moment.month in month and day_matches


def cron_tick(engine, workflow, schedule, now):
    from datetime import datetime, timezone

    moment = datetime.fromtimestamp(now, timezone.utc)
    if not schedule.matches(moment):
        return None
    fingerprint = hashlib.sha256(encode([validate(workflow), schedule.expression]).encode()).hexdigest()
    run_id = engine.submit(workflow, f"cron:{fingerprint}:{int(now) // 60}")
    return engine.run(run_id)


def watch_cron(engine, workflow, schedule):
    while True:
        cron_tick(engine, workflow, schedule, time.time())
        time.sleep(max(0.1, 60 - time.time() % 60))
