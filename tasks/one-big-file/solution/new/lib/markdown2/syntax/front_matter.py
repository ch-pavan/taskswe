import re
from typing import Any, Optional, Union

from ..dedent import _dedent
from ..logger import log


class FrontMatter:
    '''Metadata and emacs-style variables of a text'''

    # Is metadata if the content starts with optional '---'-fenced `key: value`
    # pairs. E.g. (indented for presentation):
    #   ---
    #   foo: bar
    #   another-var: blah blah
    #   ---
    #   # header
    # or:
    #   foo: bar
    #   another-var: blah blah
    #
    #   # header
    _meta_data_pattern = re.compile(r'''
        ^{0}(  # optional opening fence
            (?:
                {1}:(?:\n+[ \t]+.*)+  # indented lists
            )|(?:
                {1}:\s+>(?:\n+[ \t]+.*)+  # multiline long descriptions
            )|(?:
                {1}:[^\n]*\n?  # simple key:value pair, leading spaces allowed
            )
        ){0}  # optional closing fence
        '''.format(r'(?:---[\ \t]*\n)?', r'[ \t]*[^\s:\r\n][^:\r\n]*'), re.MULTILINE | re.VERBOSE
    )
    _key_val_list_pat = re.compile(
        r"^-[ \t]*([^\n]*)(?:\n((?:[ \t]+[^\n]+\n?)+))?",
        re.MULTILINE,
    )
    _key_val_dict_pat = re.compile(
        r"^([^:\n]+)[ \t]*:[ \t]*([^\n]*)(?:((?:\n[ \t]+[^\n]+)+))?", re.MULTILINE
    )  # grp0: key, grp1: value, grp2: multiline value
    _meta_data_fence_pattern = re.compile(r'^---[\ \t]*\n', re.MULTILINE)
    _meta_data_newline = re.compile("^\n", re.MULTILINE)

    def _extract_metadata(self, text: str) -> str:
        parts = self._split_metadata(text)
        if parts is None:
            return text
        metadata_content, tail = parts

        # _meta_data_pattern only has one capturing group, so we can assume
        # the returned type to be list[str]
        match: list[str] = re.findall(self._meta_data_pattern, metadata_content)
        if not match:
            return text

        for item in match:

            k, v = item.split(":", 1)

            # Multiline value
            if v[:3] == " >\n":
                self.metadata[k.strip()] = _dedent(v[3:]).strip()

            # Empty value
            elif v == "\n":
                self.metadata[k.strip()] = ""

            # Structured value
            elif v[0] == "\n":
                self.metadata[k.strip()] = self._parse_structured_value(v, v)

            # Simple value
            else:
                self.metadata[k.strip()] = v.strip()

        return tail

    def _split_metadata(self, text: str) -> Optional[tuple[str, str]]:
        '''Returns the metadata and the rest of the text, or None if there is no metadata'''
        if text.startswith("---"):
            fence_splits = re.split(self._meta_data_fence_pattern, text, maxsplit=2)
            if len(fence_splits) < 3:
                # A leading '---' with no closing fence is a horizontal rule (or
                # unterminated front matter), not metadata. re.split returns
                # fewer than three elements in that case, so leave text as-is.
                return None
            return fence_splits[1], fence_splits[2]

        metadata_split = re.split(self._meta_data_newline, text, maxsplit=1)
        # There is no blank line to split on when the whole document is a
        # single block (e.g. a tab-indented code block with no trailing
        # blank line), so re.split returns a single element and there is
        # no document body after the metadata.
        return metadata_split[0], metadata_split[1] if len(metadata_split) > 1 else ""

    def _parse_structured_value(self, value: str, whole: str) -> Union[list[Any], dict[str, Any]]:
        '''
        Args:
            value: the list or dict to parse
            whole: the whole value of the metadata key that it is a part of. The indentation is
                taken from there, also for nested values
        '''
        vs = value.lstrip()
        vs = value.replace(whole[: len(value) - len(vs)], "\n")[1:]

        # List
        if vs.startswith("-"):
            r: list[Any] = []
            # returned type from findall will be list[tuple[str, ...]]
            for match in re.findall(self._key_val_list_pat, vs):
                r.extend(self._parse_list_item(match, whole))
            return r

        # Dict
        else:
            return {
                match[0].strip(): (
                    match[1].strip()
                    if match[1]
                    else self._parse_structured_value(match[2], whole)
                )
                for match in re.findall(self._key_val_dict_pat, vs)
            }

    def _parse_list_item(self, match: tuple[str, ...], whole: str) -> list[Any]:
        '''Returns a list with the parsed item, or an empty one if it can't be parsed'''
        if len(match) == 2:
            val, block = match
        elif match[0] and match[1]:
            return [{match[0].strip(): match[1].strip()}]
        elif match[1]:
            # Broken case
            return []
        else:
            val, block = match[0], match[2]

        if val and not block:
            return [val.strip()]
        elif val == ">":
            return [block.strip()]
        elif block and not val:
            return [self._parse_structured_value(block, whole)]
        # Broken case
        return []

    _emacs_oneliner_vars_pat = re.compile(
        r"((?:<!--)?\s*-\*-)\s*(?:(\S[^\r\n]*?)([\r\n]\s*)?)?(-\*-\s*(?:-->)?)", re.UNICODE)

    # This regular expression is intended to match blocks like this:
    #    PREFIX Local Variables: SUFFIX
    #    PREFIX mode: Tcl SUFFIX
    #    PREFIX End: SUFFIX
    # Some notes:
    # - "[ \t]" is used instead of "\s" to specifically exclude newlines
    # - "(\r\n|\n|\r)" is used instead of "$" because the sre engine does
    #   not like anything other than Unix-style line terminators.
    _emacs_local_vars_pat = re.compile(r"""^
        (?P<prefix>(?:[^\r\n|\n|\r])*?)
        [\ \t]*Local\ Variables:[\ \t]*
        (?P<suffix>.*?)(?:\r\n|\n|\r)
        (?P<content>.*?\1End:)
        """, re.IGNORECASE | re.MULTILINE | re.DOTALL | re.VERBOSE)

    def _emacs_vars_oneliner_sub(self, match: re.Match[str]) -> str:
        if match.group(1).strip() == '-*-' and match.group(4).strip() == '-*-':
            lead_ws = re.findall(r'^\s*', match.group(1))[0]
            tail_ws = re.findall(r'\s*$', match.group(4))[0]
            return '{}<!-- {} {} {} -->{}'.format(lead_ws, '-*-', match.group(2).strip(), '-*-', tail_ws)

        start, end = match.span()
        return match.string[start: end]

    def _get_emacs_vars(self, text: str) -> dict[str, str]:
        """Return a dictionary of emacs-style local variables.

        Parsing is done loosely according to this spec (and according to
        some in-practice deviations from this):
        http://www.gnu.org/software/emacs/manual/html_node/emacs/Specifying-File-Variables.html#Specifying-File-Variables
        """
        emacs_vars = {}
        SIZE = pow(2, 13)  # 8kB

        # Search near the start for a '-*-'-style one-liner of variables.
        head = text[:SIZE]
        if "-*-" in head:
            match = self._emacs_oneliner_vars_pat.search(head)
            if match:
                self._read_oneliner_vars(match.group(2), emacs_vars)

        tail = text[-SIZE:]
        if "Local Variables" in tail:
            match = self._emacs_local_vars_pat.search(tail)
            if match:
                prefix = match.group("prefix")
                suffix = match.group("suffix")
                lines = match.group("content").splitlines(False)
                # print "prefix=%r, suffix=%r, content=%r, lines: %s"\
                #      % (prefix, suffix, match.group("content"), lines)
                if not self._is_local_vars_block(lines, prefix, suffix):
                    return {}
                self._read_local_vars(lines, prefix, suffix, emacs_vars)

        # Unquote values.
        for var, val in list(emacs_vars.items()):
            if len(val) > 1 and val.startswith('"') and val.endswith('"'):
                emacs_vars[var] = val[1:-1]

        return emacs_vars

    def _read_oneliner_vars(self, emacs_vars_str: str, emacs_vars: dict[str, str]):
        '''Add the variables of a '-*-'-style one-liner to `emacs_vars`'''
        assert '\n' not in emacs_vars_str
        emacs_var_strs = [s.strip() for s in emacs_vars_str.split(';')
                          if s.strip()]
        if len(emacs_var_strs) == 1 and ':' not in emacs_var_strs[0]:
            # While not in the spec, this form is allowed by emacs:
            #   -*- Tcl -*-
            # where the implied "variable" is "mode". This form
            # is only allowed if there are no other variables.
            emacs_vars["mode"] = emacs_var_strs[0].strip()
            return
        for emacs_var_str in emacs_var_strs:
            try:
                variable, value = emacs_var_str.strip().split(':', 1)
            except ValueError:
                log.debug("emacs variables error: malformed -*- "
                          "line: %r", emacs_var_str)
                continue
            # Lowercase the variable name because Emacs allows "Mode"
            # or "mode" or "MoDe", etc.
            emacs_vars[variable.lower()] = value.strip()

    def _is_local_vars_block(self, lines: list[str], prefix: str, suffix: str) -> bool:
        # Validate the Local Variables block: proper prefix and suffix
        # usage.
        for i, line in enumerate(lines):
            if not line.startswith(prefix):
                log.debug("emacs variables error: line '%s' "
                          "does not use proper prefix '%s'"
                          % (line, prefix))
                return False
            # Don't validate suffix on last line. Emacs doesn't care,
            # neither should we.
            if i != len(lines)-1 and not line.endswith(suffix):
                log.debug("emacs variables error: line '%s' "
                          "does not use proper suffix '%s'"
                          % (line, suffix))
                return False
        return True

    def _read_local_vars(self, lines: list[str], prefix: str, suffix: str, emacs_vars: dict[str, str]):
        '''Add the variables of a Local Variables block to `emacs_vars`'''
        # Parse out one emacs var per line.
        continued_for = None
        for line in lines[:-1]:  # no var on the last line ("PREFIX End:")
            if prefix:
                line = line[len(prefix):]  # strip prefix
            if suffix:
                line = line[:-len(suffix)]  # strip suffix
            line = line.strip()
            if continued_for:
                variable = continued_for
                if line.endswith('\\'):
                    line = line[:-1].rstrip()
                else:
                    continued_for = None
                emacs_vars[variable] += ' ' + line
            else:
                try:
                    variable, value = line.split(':', 1)
                except ValueError:
                    log.debug("local variables error: missing colon "
                              "in local variables entry: '%s'" % line)
                    continue
                # Do NOT lowercase the variable name, because Emacs only
                # allows "mode" (and not "Mode", "MoDe", etc.) in this block.
                value = value.strip()
                if value.endswith('\\'):
                    value = value[:-1].rstrip()
                    continued_for = variable
                emacs_vars[variable] = value
