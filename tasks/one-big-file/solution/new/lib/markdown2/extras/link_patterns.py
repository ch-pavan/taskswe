from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import quote

from ..extra import Extra
from ..stages import Stage

if TYPE_CHECKING:
    from ..options import _link_patterns


class LinkPatterns(Extra):
    '''
    Auto-link given regex patterns in text (e.g. bug number
    references, revision number references).
    '''
    name = 'link-patterns'
    order = (Stage.LINKS,), ()
    options: _link_patterns

    # LinkProcessor's 3000-character sentinel includes both label brackets.
    _basic_link_re = re.compile(r'!?\[(?s:.{0,2998}?)\]\(.*?\)')

    def run(self, text: str):
        link_from_hash = {}
        for regex, repl in self.options:
            replacements = self._find_replacements(text, regex, repl, link_from_hash)
            for (start, end), href in reversed(replacements):

                # Do not match against links inside brackets.
                if text[start - 1:start] == '[' and text[end:end + 1] == ']':
                    continue

                # Do not match against links in the standard markdown syntax.
                if text[start - 2:start] == '](' or text[end:end + 2] == '")':
                    continue

                # Do not match against links which are escaped.
                if text[start - 3:start] == '"""' and text[end:end + 3] == '"""':
                    text = text[:start - 3] + text[start:end] + text[end + 3:]
                    continue

                if self._is_inside_link(text, start, end):
                    continue

                escaped_href = (
                    quote(href, safe=":/?#[]@!$&'()*+,;=%")
                        # To avoid markdown <em> and <strong>:
                        .replace('*', self.md._escape_table['*'])
                        .replace('_', self.md._escape_table['_']))
                link = '<a href="{}">{}</a>'.format(escaped_href, text[start:end])
                hash = self.md._hash_span(link, link_from_hash)
                text = text[:start] + hash + text[end:]
        for hash, link in list(link_from_hash.items()):
            text = text.replace(hash, link)
        return text

    def _find_replacements(self, text: str, regex, repl, link_from_hash: dict[str, str]):
        '''Returns the position and the address of every new link'''
        replacements = []
        for match in regex.finditer(text):
            if any(self.md._match_overlaps_substr(text, match, h) for h in link_from_hash):
                continue

            if callable(repl):
                href = repl(match)
            else:
                href = match.expand(repl)
            replacements.append((match.span(), href))
        return replacements

    def _is_inside_link(self, text: str, start: int, end: int) -> bool:
        # search the text for anything that looks like a link
        for link_re in (self.md._auto_link_re, self._basic_link_re):
            for match in link_re.finditer(text):
                if any((r[0] <= start and end <= r[1]) for r in match.regs):
                    # if the link pattern start and end pos is within the bounds of
                    # something that looks like a link, then don't process it
                    return True
        return False

    def test(self, text: str):
        return True
