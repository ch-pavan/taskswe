import re
from typing import TypedDict

from ..extra import Extra
from ..fences import FENCED_CODE_BLOCK_RE
from ..hashing import _hash_text
from ..stages import Stage


class _WavedromExtraOpts(TypedDict, total=False):
    '''Options for the `Wavedrom` extra'''

    prefer_embed_svg: bool
    '''
    Use the `wavedrom` library to convert diagrams to SVGs and embed them directly.
    This will only work if the `wavedrom` library has been installed.

    Defaults to `True`
    '''


class Wavedrom(Extra):
    '''
    Support for generating Wavedrom digital timing diagrams
    '''
    name = 'wavedrom'

    # right before the fenced code blocks, and in the same places if they are taken out
    order = ('fenced-code-blocks', Stage.CODE_BLOCKS, Stage.LINK_DEFS, Stage.BLOCK_GAMUT), (Stage.PREPROCESS,)
    options: _WavedromExtraOpts

    def test(self, text: str):
        match = FENCED_CODE_BLOCK_RE.search(text)
        return match is None or match.group(2) == 'wavedrom'

    def sub(self, match: re.Match[str]) -> str:
        # dedent the block for processing
        lead_indent, waves = self.md._uniform_outdent(match.group(3))
        # default tags to wrap the wavedrom block in
        open_tag, close_tag = '<script type="WaveDrom">\n', '</script>'

        # check if the user would prefer to have the SVG embedded directly
        embed_svg = self.options.get('prefer_embed_svg', True)

        if embed_svg:
            try:
                import wavedrom
                waves = wavedrom.render(waves).tostring()
                open_tag, close_tag = '<div>', '\n</div>'
            except ImportError:
                pass

        # hash SVG to prevent <> chars being messed with
        self.md._escape_table[waves] = _hash_text(waves)

        return self.md._uniform_indent(
            '\n{}{}{}\n'.format(open_tag, self.md._escape_table[waves], close_tag),
            lead_indent, include_empty_lines=True
        )

    def run(self, text: str):
        return FENCED_CODE_BLOCK_RE.sub(self.sub, text)
