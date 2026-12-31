import re
from itertools import repeat
from typing import Optional, Union


class Indentation:
    '''Tabs and indented text'''

    def _detab_line(self, line: str) -> str:
        r"""Recusively convert tabs to spaces in a single line.

        Called from _detab()."""
        if '\t' not in line:
            return line
        chunk1, chunk2 = line.split('\t', 1)
        chunk1 += (' ' * (self.tab_width - len(chunk1) % self.tab_width))
        output = chunk1 + chunk2
        return self._detab_line(output)

    def _detab(self, text: str) -> str:
        r"""Iterate text line by line and convert tabs to spaces.

            >>> m = Markdown()
            >>> m._detab("\tfoo")
            '    foo'
            >>> m._detab("  \tfoo")
            '    foo'
            >>> m._detab("\t  foo")
            '      foo'
            >>> m._detab("  foo")
            '  foo'
            >>> m._detab("  foo\n\tbar\tblam")
            '  foo\n    bar blam'
        """
        if '\t' not in text:
            return text
        output = []
        for line in text.splitlines():
            output.append(self._detab_line(line))
        return '\n'.join(output)

    def _dedent_two_spaces_sub(self, match: re.Match[str]) -> str:
        return re.sub(r'(?m)^  ', '', match.group(1))

    def _outdent(self, text: str) -> str:
        # Remove one level of line-leading tabs or spaces
        return self._outdent_re.sub('', text)

    @staticmethod
    def _uniform_outdent(
        text: str,
        min_outdent: Optional[str] = None,
        max_outdent: Optional[str] = None
    ) -> tuple[str, str]:
        '''
        Removes the smallest common leading indentation from each (non empty)
        line of `text` and returns said indent along with the outdented text.

        Args:
            min_outdent: make sure the smallest common whitespace is at least this size
            max_outdent: the maximum amount a line can be outdented by
        '''

        # find the leading whitespace for every line
        whitespace: list[Union[str, None]] = [
            re.findall(r'^[ \t]*', line)[0] if line else None
            for line in text.splitlines()
        ]
        whitespace_not_empty = [i for i in whitespace if i is not None]

        # if no whitespace detected (ie: no lines in code block, issue #505)
        if not whitespace_not_empty:
            return '', text

        outdent = _common_indent(whitespace_not_empty, min_outdent, max_outdent)
        lines = map(_outdent_line, text.splitlines(True), whitespace, repeat(outdent))
        return outdent, ''.join(lines)

    @staticmethod
    def _uniform_indent(
        text: str,
        indent: str,
        include_empty_lines: bool = False,
        indent_empty_lines: bool = False
    ) -> str:
        '''
        Uniformly indent a block of text by a fixed amount

        Args:
            text: the text to indent
            indent: a string containing the indent to apply
            include_empty_lines: don't remove whitespace only lines
            indent_empty_lines: indent whitespace only lines with the rest of the text
        '''
        blocks = []
        for line in text.splitlines(True):
            if line.strip() or indent_empty_lines:
                blocks.append(indent + line)
            elif include_empty_lines:
                blocks.append(line)
            else:
                blocks.append('')
        return ''.join(blocks)


def _common_indent(whitespace: list[str], min_outdent: Optional[str], max_outdent: Optional[str]) -> str:
    # get minimum common whitespace
    outdent = min(whitespace)
    # adjust min common ws to be within bounds
    if min_outdent is not None:
        outdent = min([i for i in whitespace if i >= min_outdent] or [min_outdent])
    if max_outdent is not None:
        outdent = min(outdent, max_outdent)
    return outdent


def _outdent_line(line: str, line_ws: Optional[str], outdent: str) -> str:
    if line.startswith(outdent):
        # if line starts with smallest common ws, dedent it
        return line.replace(outdent, '', 1)
    elif line_ws is not None and line_ws < outdent:
        # if less indented than min common whitespace then outdent as much as possible
        return line.replace(line_ws, '', 1)
    return line
