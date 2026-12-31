import re
from typing import cast, Optional

from ..emphasis import GFMItalicAndBoldProcessor
from ..hashing import _hash_text, unhash
from ..stages import Stage


class CodeFriendly(GFMItalicAndBoldProcessor):
    '''
    Disable _ and __ for em and strong.
    '''
    name = 'code-friendly'
    order = (Stage.ITALIC_AND_BOLD,), (Stage.ITALIC_AND_BOLD,)

    def __init__(self, md, options):
        super().__init__(md, options)
        self.hash_table = {}

    def run(self, text: str):
        if self.md.order < Stage.ITALIC_AND_BOLD:
            return super().run(text)
        return unhash(text, self.hash_table)

    def process_span(
        self, open: re.Match[str], close: re.Match[str], middle: Optional[re.Match[str]] = None,
        open_syntax: Optional[str] = None, close_syntax: Optional[str] = None
    ):
        text = open.string[open.start(): close.end()]
        open_syntax = open_syntax or cast(str, open.group(1))
        close_syntax = close_syntax or cast(str, close.group(1))

        if '_' in open_syntax:
            # if using _this_ syntax, hash it to avoid processing, but don't hash the contents incase of nested syntax
            text = re.sub(r'_+', lambda m: self._hash_text(m.group(0)), text)
            return [text], None
        elif '_' in text:
            # if the text within the bold/em markers contains '_' then hash those chars to protect them from em_re
            text = (
                text[len(open_syntax): -len(close_syntax)]
                .replace('__', self._hash_text('__'))
                .replace('_', self._hash_text('_'))
            )
            return [open_syntax, text, close_syntax], None

        return super().process_span(open, close, middle, open_syntax, close_syntax)

    def _hash_text(self, text: str):
        '''
        Wrapper around `_hash_text` that updates the entries in `self.hash_table`
        '''
        # perf: avoid calling _hash_text if we can. Lookup in existing hash table
        if text in self.hash_table.values():
            return tuple(self.hash_table.keys())[tuple(self.hash_table.values()).index(text)]

        # add a prefix to it so we don't interfere with escaped/hashed chars from other stages
        hashed = _hash_text(self.name + text)
        self.hash_table[hashed] = text
        return hashed

    def test(self, text: str):
        return super().test(text) or (
            self.hash_table and re.search(r'md5-[0-9a-z]{32}', text)
        )
