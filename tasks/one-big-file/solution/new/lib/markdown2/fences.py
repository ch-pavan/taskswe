import re

FENCED_CODE_BLOCK_RE = re.compile(r'''
    (?:\n+|\A\n?|(?<=\n))
    # $1 = opening fence (captured for back-referencing), $2 = optional lang
    (^[ \t]*`{3,})\s{0,99}?([\w+\#.-]+)?\s{0,99}?\n
    (.*?)                             # $3 = code block content
    ^[ ]{0,3}\1`*[ \t]*\n           # closing fence
    ''', re.M | re.X | re.S)
