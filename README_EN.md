# AutoAgent Architect

AutoAgent Architect is a local-first text automation workbench. The current development version is **0.1.0-dev**.

Run a fixture with Python 3.11 or 3.12.

```bash
python3 -m autoagent run examples/daily-report.json
python3 -m autoagent output <run-id> report
python3 -m autoagent serve
```

The Chinese dashboard is available on the same machine at `http://127.0.0.1:8765`. The standard-library runner stores workflow snapshots and step checkpoints in SQLite. It supports text conditions, dependencies, bounded parallel evaluation, event idempotency, pause and resume, and fixed-period scheduling.

The sample workflows use local input. Codex has a Skill and CLI handoff. WorkBuddy and DeepSeek Harness use manual JSON handoff. Native platform interoperability remains unverified.

See the [Chinese guide](docs/guide.md), [platform notes](docs/platforms.md), [security policy](SECURITY.md), and [MIT license](LICENSE).
