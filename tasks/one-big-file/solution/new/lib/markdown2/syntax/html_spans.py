import re
from typing import Optional

from ..errors import MarkdownError
from ..hashing import _AMPERSAND_RE, _hash_text
from ..marks import mark_stage
from ..stages import Stage


class HtmlSpans:
    '''HTML tags inside a line, and hashing what must not be converted any more'''

    # "Sorta" because auto-links are identified as "tag" tokens.
    _sorta_html_tokenize_re = re.compile(r"""
        (
            \\*  # escapes
            (?:
                # tag
                </?
                (?:\w+)         # tag name
                (?:             # attributes
                    \s+                           # whitespace after tag
                    [^\s<>"'=/][^<>"'=/]*=        # attr name, can't start with whitespace
                    (?:"[^"]*?"|'[^']*?'|[^<>"'=/\s]+)  # value, quoted or unquoted. If unquoted, no spaces allowed
                )*
                \s*/?>
                |
                # auto-link (e.g., <http://www.activestate.com/>)
                <[\w~:/?#\[\]@!$&'\(\)*+,;%=\.\\-]+>
                |
                <!--.*?-->      # comment
                |
                <\?.*?\?>       # processing instruction
            )
        )
        """, re.X)

    # regex that checks that the start of a string is NOT escaped
    # it does this by matching pairs of `\` chars and checking that they're NOT followed by another `\`
    _is_unescaped_re = re.compile(r'^((?:\\\\)*(?!\\))')

    def _is_auto_link(self, text):
        if ':' in text:
            autolink_match = self._auto_link_re.match(text)
            if autolink_match:
                return self.safe_mode is None or self._safe_href.match(autolink_match.group(1))

        if '@' in text and self._auto_email_link_re.match(text):
            return True
        return False

    @mark_stage(Stage.HASH_HTML)
    def _hash_html_spans(self, text: str) -> str:
        # Used for safe_mode.

        # protect raw code spans from processing, as they can often contain anything that looks like HTML and
        # trips up the regex. These are encoded and processed later on anyway.
        # The span gamut doesn't always agree that these are code spans
        # (eg: a tag spanning lines changes how backticks pair up), so swap
        # any `<` for a hash that unescapes to `&lt;`. Nothing in here can
        # then come out as raw HTML (#726), and real code spans still only
        # get escaped once.
        code_hashes = {}
        lt_hash = _hash_text('&lt;')
        self._code_table['&lt;'] = lt_hash
        text = self._code_span_re.sub(
            lambda m: self._hash_span(m.group(0).replace('<', lt_hash), code_hashes),
            text
        )

        tokens = []
        split_tokens = self._sorta_html_tokenize_re.split(text)
        index = 0
        while index < len(split_tokens):
            is_html_markup = index % 2 != 0
            token = split_tokens[index]
            is_code = self._is_hashed_code_span(split_tokens, index)

            if is_html_markup and not self._is_auto_link(token) and not is_code:
                tokens.extend(self._hash_html_token(token))
            elif is_html_markup and is_code:
                # code span contents are hashed, so should be safe to just add directly
                tokens.extend(split_tokens[index: index + 3])
                index += 3
                continue
            else:
                tokens.append(self._encode_incomplete_tags(token))
            index += 1

        text = ''.join(tokens)
        # put markdown code spans back into the text for processing
        for key, code in code_hashes.items():
            text = text.replace(key, code)
        return text

    @staticmethod
    def _is_hashed_code_span(split_tokens: list[str], index: int):
        if split_tokens[index] == '<code>':
            peek_tokens = split_tokens[index: index + 3]
        elif split_tokens[index] == '</code>':
            peek_tokens = split_tokens[index - 2: index + 1]
        else:
            return False

        return re.match(r'<code>md5-[A-Fa-f0-9]{32}</code>', ''.join(peek_tokens))

    def _hash_html_token(self, token: str) -> list[str]:
        '''Returns what a tag or comment is replaced with'''
        is_comment = None
        if self.safe_mode != 'replace':
            # don't bother processing each section of comment in replace mode. Just do the whole thing
            is_comment = re.match(r'(<!--)(.*)(-->)', token)
        if is_comment:
            return [
                self._hash_span(self._sanitize_html(is_comment.group(1))),
                # sanitise but leave comment body intact for further markdown processing
                self._sanitize_html(is_comment.group(2)),
                self._hash_span(self._sanitize_html(is_comment.group(3)))
            ]
        elif self._is_unescaped_re.match(token) is None:
            # if the HTML is escaped then escape any special chars and add the token as-is
            # HTML can be snuck into escaped comment bodies - #721
            return [self._sanitize_html(self._escape_special_chars(token))]
        else:
            return [self._hash_span(self._sanitize_html(token))]

    def _unhash_html_spans(self, text: str, spans=True, code=False) -> str:
        '''
        Recursively unhash a block of text

        Args:
            spans: unhash anything from `self.html_spans`
            code: unhash code blocks
        '''
        orig = ''
        while text != orig:
            orig = text
            if spans:
                for key, sanitized in list(self.html_spans.items()):
                    text = text.replace(key, sanitized)
            if code:
                for code, key in list(self._code_table.items()):
                    text = text.replace(key, code)
        return text

    def _sanitize_html(self, s: str) -> str:
        if self.safe_mode == "replace":
            return self.html_removed_text
        elif self.safe_mode == "escape":
            replacements = [
                ('<', '&lt;'),
                ('>', '&gt;'),
            ]
            # use a smart ampersand sub to avoid re-sanitizing stuff like `&lt;`
            s = _AMPERSAND_RE.sub('&amp;', s)
            for before, after in replacements:
                s = s.replace(before, after)
            return s
        else:
            raise MarkdownError("invalid value for 'safe_mode': %r (must be "
                                "'escape' or 'replace')" % self.safe_mode)

    def _hash_span(self, text: str, hash_table: Optional[dict] = None) -> str:
        '''
        Wrapper around `_hash_text` that also adds the hash to `self.hash_spans`,
        meaning it will be automatically unhashed during conversion.

        Args:
            text: the text to hash
            hash_table: the dict to insert the hash into. If omitted will default to `self.html_spans`

        Returns:
            The hashed text
        '''
        key = _hash_text(text)
        if hash_table is not None:
            hash_table[key] = text
        else:
            self.html_spans[key] = text
        return key

    @staticmethod
    def _match_overlaps_substr(text: str, match: re.Match[str], substr: str) -> bool:
        '''
        Checks if a regex match overlaps with a substring in the given text.
        '''
        for instance in re.finditer(re.escape(substr), text):
            start, end = instance.span()
            if start <= match.start() <= end:
                return True
            if start <= match.end() <= end:
                return True
        return False
