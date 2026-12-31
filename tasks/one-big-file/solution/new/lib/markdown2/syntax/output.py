import re

from ..result import calculate_toc_html, UnicodeWithAttrs


class Output:
    '''What is added to the HTML at the end'''

    # Per <https://developer.mozilla.org/en-US/docs/HTML/Element/a> "rel"
    # should only be used in <a> tags with an "href" attribute.

    # Opens the linked document in a new window or tab
    # should only used in <a> tags with an "href" attribute.
    # same with _a_nofollow
    _a_nofollow_or_blank_links = re.compile(r"""
        <(a)
        (
            [^>]*
            href=   # href is required
            ['"]?   # HTML5 attribute values do not have to be quoted
            [^#'"]  # We don't want to match href values that start with # (like footnotes)
        )
        """,
        re.IGNORECASE | re.VERBOSE
    )

    def _add_link_attrs(self, text: str) -> str:
        do_target_blank_links = "target-blank-links" in self.extras
        do_nofollow_links = "nofollow" in self.extras

        if do_target_blank_links and do_nofollow_links:
            text = self._a_nofollow_or_blank_links.sub(r'<\1 rel="nofollow noopener" target="_blank"\2', text)
        elif do_target_blank_links:
            text = self._a_nofollow_or_blank_links.sub(r'<\1 rel="noopener" target="_blank"\2', text)
        elif do_nofollow_links:
            text = self._a_nofollow_or_blank_links.sub(r'<\1 rel="nofollow"\2', text)
        return text

    def _attach_attrs(self, text: str) -> 'UnicodeWithAttrs':
        '''Adds the final newline, and the TOC and metadata if there are any'''
        has_toc = "toc" in self.extras and self._toc
        if has_toc:
            text = self._finish_toc(text)

        text += "\n"

        # Attach attrs to output
        rv = UnicodeWithAttrs(text)

        if has_toc:
            rv.toc_html = self._toc_html

        if "metadata" in self.extras:
            rv.metadata = self.metadata
        return rv

    def _finish_toc(self, text: str) -> str:
        if self.extras['header-ids'].get('mixed'):
            # TOC will only be out of order if mixed headers is enabled
            def toc_sort(entry):
                '''Sort the TOC by order of appearance in text'''
                match = re.search(
                    # header tag, any attrs, the ID, any attrs, the text, close tag
                    r'^<(h%d).*?id=(["\'])%s\2.*>%s</\1>$' % (entry[0], entry[1], re.escape(entry[2])),
                    text, re.M
                )
                return match.start() if match else 0

            self._toc.sort(key=toc_sort)
        self._toc_html = calculate_toc_html(self._toc)

        # Prepend toc html to output
        if self.cli or (self.extras['toc'] is not None and self.extras['toc'].get('prepend', False)):
            text = f'{self._toc_html}\n{text}'
        return text
