"""`mail` and `calendar` for this task."""
import json
from pathlib import Path

import apps
from apps import Problem  # noqa: F401  used by the helper

TOOLS = ("mail", "calendar")


def new_state():
    return json.loads((Path(__file__).parent / "data.json").read_text())


def run(args, state):
    return getattr(apps, args[0])(args[1:], state), 0
