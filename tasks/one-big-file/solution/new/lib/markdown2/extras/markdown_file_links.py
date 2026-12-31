from __future__ import annotations

import re
from typing import Optional, TYPE_CHECKING

from ..link_processor import _LinkProcessorExtraOpts, LinkProcessor
from ..stages import Stage

if TYPE_CHECKING:
    from ..converter import Markdown


class _MarkdownFileLinksExtraOpts(_LinkProcessorExtraOpts, total=False):
    '''Options for the `MarkdownFileLinks` extra'''

    link_defs: bool
    '''Whether to convert link definitions as well. Default: True'''


class MarkdownFileLinks(LinkProcessor):
    '''
    Replace links to `.md` files with `.html` links, preserving query strings
    and fragments.
    '''
    name = 'markdown-file-links'
    order = (Stage.LINKS,), (Stage.LINK_DEFS,)
    options: _MarkdownFileLinksExtraOpts

    def __init__(self, md: Markdown, options: Optional[dict]):
        # override LinkProcessor defaults
        options = {'tags': ['a'], 'ref': False, **(options or {})}
        super().__init__(md, options)

    def parse_inline_anchor_or_image(self, text: str, _link_text: str, start_idx: int):
        result = super().parse_inline_anchor_or_image(text, _link_text, start_idx)
        if not result or not result[1]:
            return
        url = self._convert_url(result[1])
        if url == result[1]:
            # Leave other links available for processing by other extras.
            return
        return result[0], url, *result[2:]

    @staticmethod
    def _convert_url(url: str) -> str:
        # Split before the suffix, keeping its spelling and empty delimiters.
        path = re.split(r'[?#]', url, maxsplit=1)[0]
        if path.endswith('.md'):
            return path.removesuffix('.md') + '.html' + url[len(path):]
        return url

    def run(self, text: str):
        if Stage.LINKS > self.md.order > Stage.LINK_DEFS and self.options.get('link_defs', True):
            # running just after link defs have been stripped
            for key, url in self.md.urls.items():
                path = re.split(r'[?#]', url, maxsplit=1)[0]
                if path.endswith('.md'):
                    self.md.urls[key] = self._convert_url(url)

        return super().run(text)

    def test(self, text: str):
        # Link definitions have already been removed from text at this stage.
        return super().test(text) and (
            '.md' in text or self.md.stage == Stage.LINK_DEFS
        )
