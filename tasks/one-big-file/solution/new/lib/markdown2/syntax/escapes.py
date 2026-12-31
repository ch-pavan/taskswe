import re

from ..hashing import _AMPERSAND_RE, _ESCAPED_AMPERSAND_RE
from ..marks import mark_stage
from ..stages import Stage


class Escapes:
    '''Special characters'''

    @mark_stage(Stage.ESCAPE_SPECIAL)
    def _escape_special_chars(self, text: str) -> str:
        # Python markdown note: the HTML tokenization here differs from
        # that in Markdown.pl, hence the behaviour for subtle cases can
        # differ (I believe the tokenizer here does a better job because
        # it isn't susceptible to unmatched '<' and '>' in HTML tags).
        # Note, however, that '>' is not allowed in an auto-link URL
        # here.
        escaped = []
        is_html_markup = False
        for token in self._sorta_html_tokenize_re.split(text):
            # check token is preceded by 0 or more PAIRS of escapes, because escape pairs
            # escape themselves and don't affect the token
            if is_html_markup and self._is_unescaped_re.match(token):
                # Within tags/HTML-comments/auto-links, encode * and _
                # so they don't conflict with their use in Markdown for
                # italics and strong.  We're replacing each such
                # character with its corresponding MD5 checksum value;
                # this is likely overkill, but it should prevent us from
                # colliding with the escape values by accident.
                escape_seq, token = self._is_unescaped_re.split(token)[1:] or ('', token)
                escaped.append(
                    escape_seq.replace('\\\\', self._escape_table['\\'])
                    + token.replace('*', self._escape_table['*'])
                           .replace('_', self._escape_table['_'])
                )
            else:
                escaped.append(
                    self._encode_backslash_escapes(
                        token.replace('\\<', '&lt;').replace('\\>', '&gt;')
                    )
                )
            is_html_markup = not is_html_markup
        return ''.join(escaped)
    _naked_lt_re = re.compile(r'<(?![a-z/?\$!])', re.I)

    # Match the '>' first and look behind it, so that the regex engine can
    # scan for the '>' instead of trying every position in the text.
    _naked_gt_re = re.compile(r'''>(?<![a-z0-9?!/'"-]>)''', re.I)

    def _encode_amps_and_angles(self, text: str) -> str:
        # Smart processing for ampersands and angle brackets that need
        # to be encoded.
        # Skip each regex when the text doesn't contain its character.
        if '&' in text:
            text = _AMPERSAND_RE.sub('&amp;', text)
            text = _ESCAPED_AMPERSAND_RE.sub(r'&amp;\1', text)

        # Encode naked <'s
        if '<' in text:
            text = self._naked_lt_re.sub('&lt;', text)

        # Encode naked >'s
        # Note: Other markdown implementations (e.g. Markdown.pl, PHP
        # Markdown) don't do this.
        if '>' in text:
            text = self._naked_gt_re.sub('&gt;', text)
        return text
    _incomplete_tags_re = re.compile(r"\\*<(!--|/?\w+?(?!\w)\s*?.*?(?:[\s/]+?|$))")

    def _encode_incomplete_tags(self, text: str) -> str:
        if self.safe_mode not in ("replace", "escape"):
            return text

        if self._is_auto_link(text):
            return text  # this is not an incomplete tag, this is a link in the form <http://x.y.z>

        def incomplete_tags_sub(match):
            text = match.group()
            # hash the `&lt;` so that code blocks don't escape it a second time
            lt_hash = self._hash_span('&lt;')
            self._code_table['&lt;'] = lt_hash
            # ensure that we handle escaped incomplete tags properly by consuming and replacing the escapes
            if not self._is_unescaped_re.match(text):
                text = text.replace('\\<', lt_hash)
            return text.replace('<', lt_hash)

        text = self._incomplete_tags_re.sub(incomplete_tags_sub, text)

        return text

    def _encode_backslash_escapes(self, text: str) -> str:
        # Every search string below starts with a backslash.
        if '\\' not in text:
            return text
        for ch, escape in list(self._escape_table.items()):
            text = text.replace("\\"+ch, escape)
        return text

    def _unescape_special_chars(self, text: str) -> str:
        # Swap back in all the special characters we've hidden.
        if 'md5-' not in text:
            return text
        # Build the hash -> original mapping directly, without intermediate tuples.
        # html_blocks table is in format {hash: item} compared to usual {item: hash}
        replacements: dict[str, str] = {}
        for ch, hash in self._escape_table.items():
            replacements.setdefault(hash, ch)
        for ch, hash in self._code_table.items():
            replacements.setdefault(hash, ch)
        for hash, item in self.html_blocks.items():
            replacements.setdefault(hash, item)

        def _sub(match: re.Match) -> str:
            nonlocal replaced
            val = replacements.get(match[0])
            if val is None:
                return match[0]
            replaced = True
            return val

        # Scan once per nesting level instead of once for every stored hash.
        # Stop when a pass makes no replacement, rather than comparing the
        # whole text against the previous pass.
        replaced = True
        while replaced:
            replaced = False
            text = re.sub(r'md5-[0-9a-f]{32}', _sub, text)
        return text
