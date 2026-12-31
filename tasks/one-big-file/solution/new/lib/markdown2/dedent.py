"""Removing indentation"""

from typing import Optional


# Recipe: dedent (0.1.2)
def _dedentlines(lines: list[str], tabsize: int = 8, skip_first_line: bool = False) -> list[str]:
    """_dedentlines(lines, tabsize=8, skip_first_line=False) -> dedented lines

        "lines" is a list of lines to dedent.
        "tabsize" is the tab width to use for indent width calculations.
        "skip_first_line" is a boolean indicating if the first line should
            be skipped for calculating the indent width and for dedenting.
            This is sometimes useful for docstrings and similar.

    Same as dedent() except operates on a sequence of lines. Note: the
    lines list is modified **in-place**.
    """
    first = 1 if skip_first_line else 0
    indents = [_indent_width(line, tabsize) for line in lines[first:]]
    margin = min((indent for indent in indents if indent is not None), default=0)

    if margin > 0:
        for i in range(first, len(lines)):
            lines[i] = _remove_margin(lines[i], margin, tabsize)
    return lines


def _indent_width(line: str, tabsize: int) -> Optional[int]:
    """Return the width of the indent, or None for an all-whitespace line."""
    indent = 0
    for ch in line:
        if ch == ' ':
            indent += 1
        elif ch == '\t':
            indent += tabsize - (indent % tabsize)
        elif ch in '\r\n':
            continue  # skip all-whitespace lines
        else:
            return indent
    return None


def _remove_margin(line: str, margin: int, tabsize: int) -> str:
    removed = 0
    for j, ch in enumerate(line):
        if ch == ' ':
            removed += 1
        elif ch == '\t':
            removed += tabsize - (removed % tabsize)
        elif ch in '\r\n':
            return line[j:]  # strip up to EOL
        else:
            raise ValueError("unexpected non-whitespace char %r in "
                             "line %r while removing %d-space margin"
                             % (ch, line, margin))
        if removed >= margin:
            return ' '*(removed-margin) + line[j+1:]
    return line[removed:]


def _dedent(text: str, tabsize: int = 8, skip_first_line: bool = False) -> str:
    """_dedent(text, tabsize=8, skip_first_line=False) -> dedented text

        "text" is the text to dedent.
        "tabsize" is the tab width to use for indent width calculations.
        "skip_first_line" is a boolean indicating if the first line should
            be skipped for calculating the indent width and for dedenting.
            This is sometimes useful for docstrings and similar.

    textwrap.dedent(s), but don't expand tabs to spaces
    """
    lines = text.splitlines(True)
    _dedentlines(lines, tabsize=tabsize, skip_first_line=skip_first_line)
    return ''.join(lines)
