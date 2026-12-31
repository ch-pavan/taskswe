import re

from ..dedent import _dedent
from ..logger import log
from ..marks import mark_stage
from ..stages import Stage


class Definitions:
    '''Link definitions and footnotes'''

    @mark_stage(Stage.LINK_DEFS)
    def _strip_link_definitions(self, text: str) -> str:
        # Let fenced code blocks run before collecting either kind of
        # definition. A footnote can also look like a link definition.
        if "footnotes" in self.extras:
            text = self._strip_footnote_definitions(text)

        # Strips link definitions from text, stores the URLs and titles in
        # hash references.
        less_than_tab = self.tab_width - 1

        # Link defs are in the form:
        #   [id]: url "optional title"
        _link_def_re = re.compile(r"""
            ^[ ]{0,%d}\[(.+)\]: # id = \1
              [ \t]*
              \n?               # maybe *one* newline
              [ \t]*
            <?(.+?)>?           # url = \2
              [ \t]*
            (?:
                \n?             # maybe one newline
                [ \t]*
                (?<=\s)         # lookbehind for whitespace
                ['"(]
                ([^\n]*)        # title = \3
                ['")]
                [ \t]*
            )?  # title is optional
            (?:\n+|\Z)
            """ % less_than_tab, re.X | re.M | re.U)
        return _link_def_re.sub(self._extract_link_def_sub, text)

    def _extract_link_def_sub(self, match: re.Match[str]) -> str:
        id, url, title = match.groups()
        key = id.lower()    # Link IDs are case-insensitive
        self.urls[key] = self._encode_amps_and_angles(url)
        if title:
            self.titles[key] = title
        return ""

    def _extract_footnote_def_sub(self, match: re.Match[str]) -> str:
        id, text = match.groups()
        text = _dedent(text, skip_first_line=not text.startswith('\n')).strip()
        normed_id = re.sub(r'\W', '-', id)
        # Ensure footnote text ends with a couple newlines (for some
        # block gamut matches).
        self.footnotes[normed_id] = text + "\n\n"
        return ""

    def _strip_footnote_definitions(self, text: str) -> str:
        """A footnote definition looks like this:

            [^note-id]: Text of the note.

                May include one or more indented paragraphs.

        Where,
        - The 'note-id' can be pretty much anything, though typically it
          is the number of the footnote.
        - The first paragraph may start on the next line, like so:

            [^note-id]:
                Text of the note.
        """
        less_than_tab = self.tab_width - 1
        footnote_def_re = re.compile(r'''
            ^[ ]{0,%d}\[\^(.+)\]:   # id = \1
            [ \t]*
            (                       # footnote text = \2
              # First line need not start with the spaces.
              (?:\s*.*\n+)
              (?:
                (?:[ ]{%d} | \t)  # Subsequent lines must be indented.
                .*\n+
              )*
            )
            # Lookahead for non-space at line-start, or end of doc.
            (?:(?=^[ ]{0,%d}\S)|\Z)
            ''' % (less_than_tab, self.tab_width, self.tab_width),
            re.X | re.M)
        return footnote_def_re.sub(self._extract_footnote_def_sub, text)

    def _do_footnote_marker(self, text):
        def footnote_sub(match):
            normed_id = match.group(1)
            if normed_id not in self._footnote_numbers:
                self.footnote_ids.append(normed_id)
                self._footnote_numbers[normed_id] = (
                    len(self._footnote_numbers) + 1
                )
            return str(self._footnote_numbers[normed_id])

        return re.sub(r'%s-(.*?)(?=</a></sup>)' % self._footnote_marker, footnote_sub, text)

    def _add_footnotes(self, text: str) -> str:
        # Only referenced footnotes are listed, so there is nothing to add without any reference
        if not self.footnote_ids:
            return text

        footer = [
            '<div class="footnotes">',
            '<hr' + self.empty_element_suffix,
            '<ol>',
        ]

        if not self.footnote_title:
            self.footnote_title = "Jump back to footnote %d in the text."
        if not self.footnote_return_symbol:
            self.footnote_return_symbol = "&#8617;"

        # self.footnotes is generated in _strip_footnote_definitions, which runs re.sub on the whole
        # text. This means that the dict keys are inserted in order of appearance. Use the dict to
        # sort footnote ids by that same order
        self.footnote_ids.sort(key=lambda a: list(self.footnotes.keys()).index(a))
        for i, id in enumerate(self.footnote_ids):
            if i != 0:
                footer.append('')
            footer.append('<li id="fn-%s">' % id)
            footer.append(
                # handle any nested footnote markers
                self._do_footnote_marker(
                    self._run_block_gamut(self.footnotes[id])
                )
            )
            backlink = self._footnote_backlink(id, i+1)

            if footer[-1].endswith("</p>"):
                footer[-1] = footer[-1][:-len("</p>")] \
                    + '&#160;' + backlink + "</p>"
            else:
                footer.append("\n<p>%s</p>" % backlink)
            footer.append('</li>')
        footer.append('</ol>')
        footer.append('</div>')
        return text + '\n\n' + '\n'.join(footer)

    def _footnote_backlink(self, id: str, number: int) -> str:
        try:
            return ('<a href="#fnref-%s" ' +
                    'class="footnoteBackLink" ' +
                    'title="' + self.footnote_title + '">' +
                    self.footnote_return_symbol +
                    '</a>') % (id, number)
        except TypeError:
            log.debug("Footnote error. `footnote_title` "
                      "must include parameter. Using defaults.")
            return ('<a href="#fnref-%s" '
                'class="footnoteBackLink" '
                'title="Jump back to footnote %d in the text.">'
                '&#8617;</a>' % (id, number))
