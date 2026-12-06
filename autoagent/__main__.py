"""Command-line entry point for task execution and local management."""

import argparse
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

from .adapters import PLATFORMS, handoff
from .engine import Engine, encode
from .memory import Memory
from .planner import plan
from .scheduler import Cron, watch, watch_cron


def main(argv=None):
    parser = argparse.ArgumentParser(description="AutoAgent Architect 0.1.0-dev")
    parser.add_argument("--db", default=Path.home() / ".autoagent" / "architect.db", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("workflow", type=Path)
    run.add_argument("--event")
    for action in ("resume", "pause", "status", "output", "feedback"):
        command = commands.add_parser(action)
        command.add_argument("id", type=int)
        if action == "output":
            command.add_argument("step")
    schedule = commands.add_parser("watch")
    schedule.add_argument("workflow", type=Path)
    trigger = schedule.add_mutually_exclusive_group(required=True)
    trigger.add_argument("--interval", type=int)
    trigger.add_argument("--cron")
    stop = commands.add_parser("emergency")
    stop.add_argument("state", choices=("stop", "clear"))
    commands.add_parser("versions")
    version = commands.add_parser("run-version")
    version.add_argument("version")
    version.add_argument("--event")
    backup = commands.add_parser("backup")
    backup.add_argument("destination", type=Path)
    planner = commands.add_parser("plan")
    planner.add_argument("goal")
    planner.add_argument("--source", type=Path)
    planner.add_argument("--keyword", default="")
    planner.add_argument("--acceptance", default="")
    export = commands.add_parser("handoff")
    export.add_argument("platform", choices=PLATFORMS)
    export.add_argument("workflow", type=Path)
    memory = commands.add_parser("memory")
    memory_actions = memory.add_subparsers(dest="memory_action", required=True)
    save = memory_actions.add_parser("save")
    save.add_argument("kind", choices=Memory.KINDS)
    save.add_argument("title")
    save.add_argument("file", type=Path)
    save.add_argument("--consent", action="store_true")
    search = memory_actions.add_parser("search")
    search.add_argument("query")
    delete = memory_actions.add_parser("delete")
    delete.add_argument("note_id", type=int)
    memory_actions.add_parser("export")
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--webhook-workflow", type=Path)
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
                    if args.cron is None:
                        watch(engine, workflow, args.interval)
                    else:
                        watch_cron(engine, workflow, Cron(args.cron))
                    return 0
                result = engine.run(engine.submit(workflow, args.event or str(uuid4())))
            elif args.command == "emergency":
                stopped = args.state == "stop"
                engine.emergency_stop(stopped)
                result = {"stopped": stopped}
            elif args.command == "versions":
                result = engine.versions()
            elif args.command == "run-version":
                workflow = engine.definition(args.version)
                result = engine.run(engine.submit(workflow, args.event or str(uuid4())))
            elif args.command == "backup":
                engine.backup(args.destination)
                result = {"backup": str(args.destination)}
            elif args.command == "memory":
                memory = Memory(engine)
                if args.memory_action == "save":
                    result = {"id": memory.save(args.kind, args.title, args.file.read_text(encoding="utf-8"),
                                                consent=args.consent)}
                elif args.memory_action == "search":
                    result = memory.retrieve(args.query)
                elif args.memory_action == "delete":
                    result = {"deleted": memory.delete(args.note_id)}
                else:
                    result = memory.export()
            elif args.command == "serve":
                from .web import start

                webhook = None
                if args.webhook_workflow:
                    workflow = json.loads(args.webhook_workflow.read_text(encoding="utf-8"))
                    key = os.environ.get("AUTOAGENT_WEBHOOK_KEY", "").encode()
                    webhook = (workflow, key)
                start(engine, args.port, webhook)
                return 0
            elif args.command == "resume":
                result = engine.resume(args.id)
            elif args.command == "output":
                result = engine.output(args.id, args.step)
            elif args.command == "feedback":
                result = engine.feedback(args.id)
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
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
