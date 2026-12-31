import re

from ..extra import Extra
from ..stages import Stage


class TelegramSpoiler(Extra):
    name = 'tg-spoiler'
    order = (), (Stage.ITALIC_AND_BOLD,)
    _tg_spoiler_re = re.compile(r"\|\|\s?(.+?)\s?\|\|", re.S)

    def run(self, text: str):
        return self._tg_spoiler_re.sub(r"<tg-spoiler>\1</tg-spoiler>", text)

    def test(self, text: str):
        return '||' in text
