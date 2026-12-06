"""Portable handoff formats for supported platform workflows."""

from . import codex, dsh, workbuddy

PLATFORMS = {"codex": codex, "dsh": dsh, "workbuddy": workbuddy}


def handoff(platform, workflow):
    from ..engine import validate

    return {"platform": platform, "workflow": validate(workflow), **PLATFORMS[platform].instructions()}
