"""Deterministic workflow tools; no shell execution or external writes."""
import json
from pathlib import Path

def execute(step, state, workspace):
    kind = step["type"]
    value = step["value"]
    if kind == "note":
        state.append(str(value))
    elif kind == "require_text":
        if not value or value not in "\n".join(state):
            raise ValueError("verification failed")
    elif kind == "deduplicate":
        state[:] = list(dict.fromkeys(state))
    elif kind == "filter_text":
        state[:] = [line for line in state if value in line]
    elif kind == "report":
        root = Path(workspace).resolve()
        root.mkdir(parents=True, exist_ok=True)
        if not isinstance(value, str) or Path(value).name != value or not value.endswith(".json"):
            raise ValueError("report must be a JSON filename")
        target = root / value
        with target.open("x", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    else:
        raise ValueError("unsupported step: " + kind)
