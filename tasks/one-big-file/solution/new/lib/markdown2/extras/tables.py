import re

from ..converter import Markdown
from ..extra import Extra
from ..stages import Stage


class Tables(Extra):
    '''
    Tables using the same format as GFM
    <https://help.github.com/articles/github-flavored-markdown#tables> and
    PHP-Markdown Extra <https://michelf.ca/projects/php-markdown/extra/#table>.
    '''
    name = 'tables'
    order = (), (Stage.LISTS,)

    def run(self, text: str):
        """Copying PHP-Markdown and GFM table syntax. Some regex borrowed from
        https://github.com/michelf/php-markdown/blob/lib/Michelf/Markdown.php#L2538
        """
        less_than_tab = self.md.tab_width - 1
        table_re = re.compile(r'''
                (?:(?<=\n)|\A\n?)             # leading blank line

                ^[ ]{0,%d}                      # allowed whitespace
                (.*[|].*)[ ]*\n                   # $1: header row (at least one pipe)

                ^[ ]{0,%d}                      # allowed whitespace
                (                               # $2: underline row
                    # underline row with leading bar
                    (?:  \|\ *:?-+:?\ *  )+  \|? \s?[ ]*\n
                    |
                    # or, underline row without leading bar
                    (?:  \ *:?-+:?\ *\|  )+  (?:  \ *:?-+:?\ *  )? \s?[ ]*\n
                )

                (                               # $3: data rows
                    (?:
                        ^[ ]{0,%d}(?!\ )         # ensure line begins with 0 to less_than_tab spaces
                        .*\|.*[ ]*\n
                    )*
                )
            ''' % (less_than_tab, less_than_tab, less_than_tab), re.M | re.X)
        return table_re.sub(self.sub, text)

    @staticmethod
    def _split_row(row: str) -> list[str]:
        row = row.strip().removeprefix('|')
        # An escaped final pipe belongs to the last cell, not the table border.
        if not row.endswith(r'\|'):
            row = row.removesuffix('|')
        code_spans = list(Markdown._code_span_re.finditer(row))
        code_starts = {m.start(2) for m in code_spans}
        code_ends = {m.end() for m in code_spans}
        cells, start = [], 0
        for m in re.finditer(r'(?<!\\)\|', row):
            pos = m.start()
            # A pipe after an opening backtick delimiter stays in the cell.
            # A pipe after the matching closing delimiter is a cell border.
            if pos and row[pos - 1] == '`':
                if pos in code_starts or (
                    pos not in code_ends and row.count('`', 0, pos) % 2
                ):
                    continue
            cells.append(row[start:m.start()])
            start = m.end()
        cells.append(row[start:])
        return [re.sub(r'\\\|', '|', cell.strip()) for cell in cells]


    def _format_cells(self, tag: str, cols: list[str], align_from_col_idx: dict[int, str]) -> list[str]:
        return [
            '  <{}{}>{}</{}>'.format(tag, align_from_col_idx.get(col_idx, ''), self.md._run_span_gamut(col), tag)
            for col_idx, col in enumerate(cols)
        ]

    def sub(self, match: re.Match[str]) -> str:
        head, underline, body = match.groups()

        # Determine aligns for columns.
        delimiter_cols = self._split_row(underline)
        align_from_col_idx = {}
        for col_idx, col in enumerate(delimiter_cols):
            if col[0] == ':' and col[-1] == ':':
                align_from_col_idx[col_idx] = ' style="text-align:center;"'
            elif col[0] == ':':
                align_from_col_idx[col_idx] = ' style="text-align:left;"'
            elif col[-1] == ':':
                align_from_col_idx[col_idx] = ' style="text-align:right;"'

        # thead
        hlines = [
            '<table%s>' % self.md._html_class_str_from_tag('table'),
            '<thead%s>' % self.md._html_class_str_from_tag('thead'),
            '<tr>'
        ]
        header_cols = self._split_row(head)
        if len(header_cols) != len(delimiter_cols):
            return match.group(0)
        column_count = len(header_cols)
        hlines.extend(self._format_cells('th', header_cols, align_from_col_idx))
        hlines.append('</tr>')
        hlines.append('</thead>')

        # tbody
        body = body.strip('\n')
        if body:
            hlines.append('<tbody>')
            for line in body.split('\n'):
                hlines.append('<tr>')
                cols = self._split_row(line)
                cols.extend([''] * (column_count - len(cols)))
                cols = cols[:column_count]
                hlines.extend(self._format_cells('td', cols, align_from_col_idx))
                hlines.append('</tr>')
            hlines.append('</tbody>')
        hlines.append('</table>')

        return '\n'.join(hlines) + '\n'
