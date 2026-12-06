"""Command-line entry point for task execution and local management."""

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

from .adapters import PLATFORMS, handoff
from .engine import Engine, encode
from .planner import plan
from .scheduler import watch


def main(argv=None):
    parser = argparse.ArgumentParser(description="AutoAgent Architect 0.1.0-dev")
    parser.add_argument("--db", default=Path.home() / ".autoagent" / "architect.db", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("workflow", type=Path)
    run.add_argument("--event")
    for action in ("resume", "pause", "status", "output"):
        command = commands.add_parser(action)
        command.add_argument("id", type=int)
        if action == "output":
            command.add_argument("step")
    schedule = commands.add_parser("watch")
    schedule.add_argument("workflow", type=Path)
    schedule.add_argument("--interval", required=True, type=int)
    planner = commands.add_parser("plan")
    planner.add_argument("goal")
    planner.add_argument("--source", type=Path)
    planner.add_argument("--keyword", default="")
    planner.add_argument("--acceptance", default="")
    export = commands.add_parser("handoff")
    export.add_argument("platform", choices=PLATFORMS)
    export.add_argument("workflow", type=Path)
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            source = args.source.read_text(encoding="utf-8") if args.source else ""
            result = plan(args.goal, source, args.keyword, args.acceptance)
        elif args.command == "handoff":
            workflow = json.loads(args.workflow.read_text(encoding="utf-8"))
            result = handoff(args.platform, workflow)
        else:
            engine = Engine(args.db)
            if args.command in {"run", "watch"}:
                workflow = json.loads(args.workflow.read_text(encoding="utf-8"))
                if args.command == "watch":
                    watch(engine, workflow, args.interval)
                    return 0
                result = engine.run(engine.submit(workflow, args.event or str(uuid4())))
            elif args.command == "serve":
                from .web import start

                start(engine, args.port)
                return 0
            elif args.command == "resume":
                result = engine.resume(args.id)
            elif args.command == "output":
                result = engine.output(args.id, args.step)
            else:
                if args.command == "pause":
                    engine.pause(args.id)
                result = engine.get(args.id)
        print(encode(result))
        return int(isinstance(result, dict) and result.get("status") == "failed")
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
