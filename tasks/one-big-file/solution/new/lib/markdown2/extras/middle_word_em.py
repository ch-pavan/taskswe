from __future__ import annotations

import re
from typing import TYPE_CHECKING, Union

from ..emphasis import GFMItalicAndBoldProcessor
from ..hashing import _hash_text
from ..stages import Stage

if TYPE_CHECKING:
    from ..converter import Markdown


class MiddleWordEm(GFMItalicAndBoldProcessor):
    '''
    Allows or disallows emphasis syntax in the middle of words,
    defaulting to allow. Disabling this means that `this_text_here` will not be
    converted to `this<em>text</em>here`.
    '''
    name = 'middle-word-em'

    order = ('code-friendly', Stage.ITALIC_AND_BOLD), (Stage.ITALIC_AND_BOLD,)

    def __init__(self, md: Markdown, options: Union[dict, bool, None]):
        '''
        Args:
            md: the markdown instance
            options: can be bool for backwards compatibility but will be converted to a dict
                in the constructor. All options are:
                - allowed (bool): whether to allow emphasis in the middle of a word.
                    If `options` is a bool it will be placed under this key.
        '''
        if isinstance(options, bool):
            options = {'allowed': options}
        else:
            options = options or {}
        options.setdefault('allowed', True)
        super().__init__(md, options)

        escaped_hashes = '|'.join(md._escape_table.values())

        self.middle_word_em_re = re.compile(
            r'''
            (?<!^)         # To be middle of a word, it cannot be at the start of the input
            (?<![*_\W])    # cannot be preceeded by em char or non word char (must be in middle of word)
            (?<!%s)        # cannot be preceeded by a hashed escape char either
            ([*_])         # em char
            (?=\S)         # must be followed by non-whitespace char
            (?!
                [*_]|$|\W  # cannot be followed by another em char, EOF or a non-word char
                |%s        # Also cannot be followed by any of the escaped non-word chars
            )
            ''' % (escaped_hashes, escaped_hashes),
            re.X | re.M
        )

        # add a prefix to it so we don't interfere with escaped/hashed chars from other stages
        self.hash_table = {
            '_': _hash_text(self.name + '_'),
            '*': _hash_text(self.name + '*')
        }

    def run(self, text: str):
        if self.options['allowed']:
            # if middle word em is allowed, do nothing. This extra's only use is to prevent them
            return text

        # hash all em chars in the middle of words to prevent em_re from picking up on them
        if self.md.order < self.md.stage:
            text = self.middle_word_em_re.sub(self.sub, text)

        # put all the em chars back
        if self.md.order > self.md.stage:
            text = text.replace(self.hash_table['_'], '_')
            text = text.replace(self.hash_table['*'], '*')

        return text

    def sub(self, match: re.Match[str]):
        if match.re != self.middle_word_em_re:
            return super().sub(match)

        syntax = match.group(1)
        return self.hash_table[syntax]

    def test(self, text: str):
        return super().test(text) or (
            self.hash_table and re.search(r'md5-[0-9a-z]{32}', text)
        )
