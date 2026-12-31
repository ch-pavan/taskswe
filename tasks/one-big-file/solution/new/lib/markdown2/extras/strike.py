import re

from ..extra import Extra
from ..stages import Stage


class Strike(Extra):
    '''
    Text inside of double tilde is ~~strikethrough~~
    '''
    name = 'strike'
    order = (Stage.ITALIC_AND_BOLD,), ()
    _strike_re = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~", re.S)

    def run(self, text: str):
        return self._strike_re.sub(r"<s>\1</s>", text)

    def test(self, text: str):
        return '~~' in text
