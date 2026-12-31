"""
The extras. Each one has a file of its own here, and nothing else has to know about it: a new extra
is added by adding a file, and one is taken out by deleting its file.
"""

import importlib
import inspect
import pkgutil
from typing import Any

from ..extra import Extra


def load() -> dict[str, Any]:
    '''Registers every extra in this folder and returns all the classes that its files define'''
    classes = {}
    for info in pkgutil.iter_modules(__path__):
        module = importlib.import_module(f'{__name__}.{info.name}')
        for name, value in vars(module).items():
            # leave out the classes that a file only imports
            if inspect.isclass(value) and value.__module__ == module.__name__:
                classes[name] = value

    waiting = {
        c.name: c for c in classes.values()
        if issubclass(c, Extra) and hasattr(c, 'name') and not inspect.isabstract(c)
    }
    while waiting:
        _register(next(iter(waiting.values())), waiting)
    return classes


def _register(extra: type[Extra], waiting: dict[str, type[Extra]]):
    '''
    Registers an extra after those that its `order` mentions, because it gets its place next to
    them. Apart from that, the names of the files don't matter.
    '''
    del waiting[extra.name]
    for item in (*extra.order[0], *extra.order[1]):
        name = getattr(item, 'name', item)
        if inspect.isclass(item) or isinstance(item, str):
            if name in waiting:
                _register(waiting[name], waiting)
    extra.register()
