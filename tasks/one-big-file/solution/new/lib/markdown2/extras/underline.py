import re

from ..extra import Extra
from ..stages import Stage


class Underline(Extra):
    '''
    Text inside of double dash is --underlined--.
    '''
    name = 'underline'
    order = (Stage.ITALIC_AND_BOLD,), ()
    _underline_re = re.compile(r"(?<!<!)--(?!>)(?=\S)(.+?)(?<=\S)(?<!<!)--(?!>)", re.S)

    def run(self, text: str):
        return self._underline_re.sub(r"<u>\1</u>", text)

    def test(self, text: str):
        return '--' in text
