"""Runs the extras before and after the stages of a conversion"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from .extra import Extra

if TYPE_CHECKING:
    from .converter import Markdown
    from .stages import Stage


def _run_extras(md: Markdown, text, stage: Stage, when: int):
    '''Runs the extras that come before (0) or after (1) this `Stage`'''
    if stage in Extra._exec_order:
        for klass in Extra._exec_order[stage][when]:
            if klass.name not in md.extra_classes:
                continue
            extra = md.extra_classes[klass.name]
            if extra.test(text):
                text = extra.run(text)
    return text


def mark_stage(stage: Stage):
    '''
    Decorator that handles executing relevant `Extra`s before and after this `Stage` executes.
    '''
    def wrapper(func):
        @functools.wraps(func)
        def inner(md: 'Markdown', text, *args, **kwargs):
            md.stage = stage
            # set "order" prop so extras can tell if they're being invoked before/after the stage
            md.order = stage - 0.5
            text = _run_extras(md, text, stage, 0)

            md.order = stage
            text = func(md, text, *args, **kwargs)
            md.order = stage + 0.5
            return _run_extras(md, text, stage, 1)

        return inner

    return wrapper
