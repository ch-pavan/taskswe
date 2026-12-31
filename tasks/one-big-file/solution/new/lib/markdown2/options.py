"""Types and defaults of the options, and reading extras that are given as text"""

import re
from collections.abc import Iterable
from typing import Any, Callable, Literal, Union

_safe_mode = Literal['replace', 'escape']
_extras_dict = dict[str, Any]
_extras_param = Union[list[str], _extras_dict]
_link_patterns = Iterable[tuple[re.Pattern[str], Union[str, Callable[[re.Match[str]], str]]]]

DEFAULT_TAB_WIDTH = 4


def parse_extras(names: Iterable[str]) -> _extras_dict:
    '''Turns names of extras like `toc` or `demote-headers=2` into a dict of extras'''
    extras = {}
    for e in names:
        if '=' in e:
            ename, earg = e.split('=', 1)
            try:
                earg = int(earg)
            except ValueError:
                pass
        else:
            ename, earg = e, None
        extras[ename] = earg
    return extras
