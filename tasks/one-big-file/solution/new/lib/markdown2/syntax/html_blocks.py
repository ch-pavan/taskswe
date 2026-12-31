import html
import re
from typing import Callable, Optional, Union

from ..hashing import _hash_text
from ..helpers import _curry, _hr_tag_re_from_tab_width, _xml_oneliner_re_from_tab_width
from ..marks import mark_stage
from ..stages import Stage


class HtmlBlocks:
    '''HTML blocks in the text, which are taken out before the rest is converted'''

    # https://developer.mozilla.org/en-US/docs/Glossary/Void_element
    # technically "self closing tags" (eg: <hr />) are not real HTML but noone cares
    _void_tags = 'area|base|br|col|embed|hr|img|input|link|meta|param|source|track|wbr'

    # I broke out the html5 tags here and add them to _block_tags_a and
    # _block_tags_b.  This way html5 tags are easy to keep track of.
    _html5tags = (
        '|address|article|aside|canvas|details|dialog|figcaption|figure|footer|header|hgroup|main|nav'
        '|section|summary|video'
    )

    _block_tags_a = (
        'blockquote|body|dd|del|div|dl|dt|fieldset|form|h[1-6]|head|hr|html|iframe|ins|li|math|noscript'
        '|ol|p|pre|script|style|table|tfoot|ul'
    )
    _block_tags_a += _html5tags
    _strict_tag_block_re = re.compile(r"""
        (                       # save in \1
            ^                   # start of line  (with re.M)
            <(%s)               # start tag = \2
            \b                  # word break
            (.*\n)*?            # any number of lines, minimally matching
            </\2>               # the matching end tag
            [ \t]*              # trailing spaces/tabs
            (?=\n+|\Z)          # followed by a newline or end of document
        )
        """ % _block_tags_a,
        re.X | re.M)
    _block_tags_b = 'blockquote|div|dl|fieldset|form|h[1-6]|head|iframe|math|noscript|ol|p|pre|script|style|table|ul'
    _block_tags_b += _html5tags
    _span_tags = (
        'a|abbr|acronym|b|bdo|big|br|button|cite|code|dfn|em|i|img|input|kbd|label|map|object|output|q'
        '|samp|script|select|small|span|strong|sub|sup|textarea|time|tt|var'
    )
    _liberal_tag_block_re = re.compile(r"""
        (                       # save in \1
            ^                   # start of line  (with re.M)
            <(%s)               # start tag = \2
            \b                  # word break
            (.*\n)*?            # any number of lines, minimally matching
            .*</\2>             # the matching end tag
            [ \t]*              # trailing spaces/tabs
            (?=\n+|\Z)          # followed by a newline or end of document
        )
        """ % _block_tags_b,
        re.X | re.M)
    _html_markdown_attr_re = re.compile(
        # markdown attr, with optional assignment to true, must be followed by whitespace/boundary/closing tag chars
        r'''\s+markdown(?:="1"|='1'|=1)?(?![^\s/>\b])''')

    def _hash_html_block_sub(
        self,
        match: Union[re.Match[str], str],
        raw: bool = False
    ) -> str:
        if isinstance(match, str):
            html = match
            tag = None
        else:
            html = match.group(1)
            try:
                tag = match.group(2)
            except IndexError:
                tag = None

        if not tag:
            m = re.match(r'.*?<(\S).*?\s*>', html, re.S)
            # tag shouldn't be none but make the assertion for type checker
            assert m is not None
            tag = m.group(1)

        if raw and self.safe_mode:
            html = self._sanitize_html(html)
        elif 'markdown-in-html' in self.extras and 'markdown' in html:
            first_line = html.split('\n', 1)[0]
            m = self._html_markdown_attr_re.search(first_line)
            if m:
                return self._hash_html_around_markdown(html, tag, m)
        elif self.extras.get('header-ids', {}).get('mixed') and self._h_tag_re.match(html):
            html = self._h_tag_re.sub(self._h_tag_sub, html)
        key = _hash_text(html)
        self.html_blocks[key] = html
        return "\n\n" + key + "\n\n"

    def _hash_html_around_markdown(self, html: str, tag: str, attr: re.Match[str]) -> str:
        '''Hash the opening and closing tag of a block that has a `markdown` attribute, but not what's inside'''
        lines = html.split('\n')
        # if MD is on same line as opening tag then split across two lines
        lines = list(filter(None, (re.split(r'(.*?<%s.*markdown.*?>)' % tag, lines[0])))) + lines[1:]
        # if MD on same line as closing tag, split across two lines
        lines = lines[:-1] + list(filter(None, re.split(r'(\s*?</%s>.*?$)' % tag, lines[-1])))
        # extract key sections of the match
        first_line = lines[0]
        middle = '\n'.join(lines[1:-1])
        last_line = lines[-1]
        # remove `markdown="1"` or `markdown` attr from tag
        first_line = first_line[:attr.start()] + first_line[attr.end():]
        # hash the HTML segments to protect them
        f_key = _hash_text(first_line)
        self.html_blocks[f_key] = first_line
        l_key = _hash_text(last_line)
        self.html_blocks[l_key] = last_line
        return ''.join(["\n\n", f_key,
            "\n\n", middle, "\n\n",
            l_key, "\n\n"])

    @mark_stage(Stage.HASH_HTML)
    def _hash_html_blocks(self, text: str, raw: bool = False) -> str:
        """Hashify HTML blocks

        We only want to do this for block-level HTML tags, such as headers,
        lists, and tables. That's because we still want to wrap <p>s around
        "paragraphs" that are wrapped in non-block-level tags, such as anchors,
        phrase emphasis, and spans. The list of tags we're looking for is
        hard-coded.

        @param raw {boolean} indicates if these are raw HTML blocks in
            the original source. It makes a difference in "safe" mode.
        """
        if '<' not in text:
            return text

        # Pass `raw` value into our calls to self._hash_html_block_sub.
        hash_html_block_sub = _curry(self._hash_html_block_sub, raw=raw)

        # First, look for nested blocks, e.g.:
        #   <div>
        #       <div>
        #       tags for inner block must be indented.
        #       </div>
        #   </div>
        #
        # The outermost tags must start at the left margin for this to match, and
        # the inner nested divs must be indented.
        # We need to do this before the next, more liberal match, because the next
        # match will start at the first `<div>` and stop at the first `</div>`.
        text = self._strict_tag_block_sub(text, self._block_tags_a, hash_html_block_sub)

        # Now match more liberally, simply from `\n<tag>` to `</tag>\n`
        text = self._liberal_tag_block_re.sub(hash_html_block_sub, text)

        # now do the same for spans that are acting like blocks
        # eg: an anchor split over multiple lines for readability
        text = self._strict_tag_block_sub(
            text, self._span_tags,
            # inline elements can't contain block level elements, so only span gamut is required
            lambda t: hash_html_block_sub(self._run_span_gamut(t))
        )

        # Special case just for <hr />. It was easier to make a special
        # case than to make the other regex more complicated.
        if "<hr" in text:
            _hr_tag_re = _hr_tag_re_from_tab_width(self.tab_width)
            text = _hr_tag_re.sub(hash_html_block_sub, text)

        # Special case for standalone HTML comments:
        if "<!--" in text:
            text = self._hash_html_comments(text, raw)

        if "xml" in self.extras:
            # Treat XML processing instructions and namespaced one-liner
            # tags as if they were block HTML tags. E.g., if standalone
            # (i.e. are their own paragraph), the following do not get
            # wrapped in a <p> tag:
            #    <?foo bar?>
            #
            #    <xi:include xmlns:xi="http://www.w3.org/2001/XInclude" href="chapter_1.md"/>
            _xml_oneliner_re = _xml_oneliner_re_from_tab_width(self.tab_width)
            text = _xml_oneliner_re.sub(hash_html_block_sub, text)

        return text

    def _hash_html_comments(self, text: str, raw: bool) -> str:
        '''Hash the HTML comments that are a paragraph of their own'''
        start = 0
        while True:
            # Delimiters for next comment block.
            try:
                start_idx = text.index("<!--", start)
                end_idx = text.index("-->", start_idx) + 3
            except ValueError:
                break

            # Start position for next comment block search.
            start = end_idx

            # Validate whitespace before comment.
            if start_idx:
                start_idx = self._start_of_comment_block(text, start_idx)
                if start_idx is None:
                    break

            # Validate whitespace after comment.
            # - Any number of spaces and tabs.
            while end_idx < len(text) and text[end_idx] in ' \t':
                end_idx += 1
            # - Must be following by 2 newlines or hit end of text.
            if text[end_idx:end_idx+2] not in ('', '\n', '\n\n'):
                continue

            # Escape and hash (must match `_hash_html_block_sub`).
            html = text[start_idx:end_idx]
            if raw and self.safe_mode:
                html = self._sanitize_html(html)
            key = _hash_text(html)
            self.html_blocks[key] = html
            text = text[:start_idx] + "\n\n" + key + "\n\n" + text[end_idx:]
        return text

    def _start_of_comment_block(self, text: str, start_idx: int) -> Optional[int]:
        '''
        Returns where the whitespace before a comment starts, or None if the comment is not a
        paragraph of its own
        '''
        # - Up to `tab_width - 1` spaces before start_idx.
        for i in range(self.tab_width - 1):
            if text[start_idx - 1] != ' ':
                break
            start_idx -= 1
            if start_idx == 0:
                break
        # - Must be preceded by 2 newlines or hit the start of
        #   the document.
        if start_idx == 0:
            return start_idx
        elif start_idx == 1 and text[0] == '\n':
            return 0  # to match minute detail of Markdown.pl regex
        elif text[start_idx-2:start_idx] == '\n\n':
            return start_idx
        return None

    def _strict_tag_block_sub(
        self,
        text: str,
        html_tags_re: str,
        callback: Callable[[str], str],
        allow_indent: bool = False
    ) -> str:
        '''
        Finds and substitutes HTML blocks within blocks of text

        Args:
            text: the text to search
            html_tags_re: a regex pattern of HTML block tags to match against.
                For example, `Markdown._block_tags_a`
            callback: callback function that receives the found HTML text block and returns a new str
            allow_indent: allow matching HTML blocks that are not completely outdented
        '''
        tag_count = 0
        current_tag = html_tags_re
        block = ''
        result = ''

        for chunk in text.splitlines(True):
            is_markup = re.match(
                r'^(\s{{0,{}}})(?:</code>(?=</pre>))?(</?({})\b>?)'.format('' if allow_indent else '0', current_tag),
                chunk
            )
            block += chunk

            if is_markup:
                if (
                    # if close tag in the same line
                    self._tag_is_closed(is_markup.group(3), chunk)
                    # or if we have an orphaned close tag
                    or (tag_count == 0 and is_markup.group(2).startswith('</'))
                ):
                    is_markup = None
                else:
                    # add up all the open/close tags possibly in the same line and add that to the total
                    current_tag = is_markup.group(3)
                    tag_count += self._tag_imbalance(current_tag, chunk)
            elif current_tag != html_tags_re and current_tag in chunk:
                # if we're looking for a specific tag then check for any opens/closes later on in the
                # line that may throw off our count
                tag_count += self._tag_imbalance(current_tag, chunk)

            if tag_count == 0:
                if is_markup:
                    block = callback(block.rstrip('\n'))  # remove trailing newline
                current_tag = html_tags_re
                result += block
                block = ''

        result += block

        return result

    def _tag_is_closed(self, tag_name: str, text: str) -> bool:
        if re.match(self._void_tags, tag_name):
            return True

        # check if number of open tags == number of close tags
        # find all open tags on each line. Tags split over multiple lines are
        # ignored, as with the original <tag.*?> regex. Stopping at the first
        # unclosed <tag on a line keeps the scan linear.
        open_tag = '<%s' % tag_name
        open_count = 0
        for line in text.splitlines():
            pos = line.find(open_tag)
            while pos != -1:
                end = line.find('>', pos)
                if end == -1:
                    break
                open_count += 1
                pos = line.find(open_tag, end + 1)
        if open_count != text.count('</%s>' % tag_name):
            return False

        # check that close tag position is AFTER open tag
        close_index = text.find(f'</{tag_name}')
        open_index = text.find(f'<{tag_name}')
        return open_index != -1 and close_index != -1 and open_index < close_index

    def _tag_imbalance(self, tag_name: str, text: str) -> int:
        '''
        Find imbalanced HTML tags in some text

        Args:
            tag_name: the name of the tag (eg: "ul")
            text: the text to search

        Returns:
            0 for balanced tags, positive int for more opening tags than closing, negative int for
            more closing tags than opening
        '''
        if re.match(self._void_tags, tag_name):
            return 0

        count = 0
        for tag in re.finditer(r'<(/)?%s\b>?' % tag_name, text):
            if tag.group(1):
                count -= 1
            else:
                count += 1
        return count
