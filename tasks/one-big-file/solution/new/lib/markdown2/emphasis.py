"""Italics and bold"""

from __future__ import annotations

import functools
import re
from abc import abstractmethod
from collections.abc import Iterator
from typing import cast, Dict, List, Literal, Optional, Tuple, TYPE_CHECKING, Union

from .extra import Extra
from .hashing import _hash_text, unhash
from .stages import Stage

if TYPE_CHECKING:
    from .converter import Markdown

STRONG_RE = re.compile(r"(\*\*|__)(?=\S)(.+?[*_]?)(?<=\S)\1", re.S)
EM_RE = re.compile(r"(\*|_)(?=\S)(.*?\S)\1", re.S)


class ItalicAndBoldProcessor(Extra):
    '''
    An ABC that provides hooks for dealing with italics and bold syntax.
    This class is set to trigger both before AND after the italics and bold stage.
    This allows any child classes to intercept instances of bold or italic syntax and
    change the output or hash it to prevent it from being processed.

    After the I&B stage any hashes in the `hash_tables` instance variable are replaced.
    '''
    name = 'italic-and-bold-processor'
    order = (Stage.ITALIC_AND_BOLD,), (Stage.ITALIC_AND_BOLD,)

    strong_re = STRONG_RE

    em_re = EM_RE

    def __init__(self, md: Markdown, options: Optional[dict]):
        super().__init__(md, options)
        self.hash_table = {}

    def run(self, text: str):
        if self.md.order < Stage.ITALIC_AND_BOLD:
            text = self.strong_re.sub(self.sub, text)
            text = self.em_re.sub(self.sub, text)
        else:
            text = unhash(text, self.hash_table)
        return text

    @abstractmethod
    def sub(self, match: re.Match[str]) -> str:
        # do nothing. Let `Markdown._do_italics_and_bold` do its thing later
        return match.string[match.start(): match.end()]

    def sub_hash(self, match: re.Match[str]) -> str:
        substr = match.string[match.start(): match.end()]
        return self.md._hash_span(substr, self.hash_table)

    def test(self, text: str):
        if self.md.order < Stage.ITALIC_AND_BOLD:
            return '*' in text or '_' in text
        return self.hash_table and re.search(r'md5-[0-9a-z]{32}', text)


class _DelimiterRuns:
    '''What is known about a text while its delimiter runs are processed from left to right'''

    def __init__(self):
        self.opens = {'*': [], '_': []}
        '''Mapping of em type to a list of opening runs of that em type'''
        self.unused_opens = {'*': {}, '_': {}}
        '''
        Mapping of em type to another mapping of unused opening runs of that em type.
        An unused run is one that has been skipped, or only partially consumed (eg: **foo*) and
        could be consumed by another closing run. The inner mapping is a mapping of the
        delimiter run to an offset number, which is the number of characters from that run that
        have been consumed so far
        '''
        self.unused_closes = {'*': [], '_': []}
        '''
        Mapping of em type to a list of closing delimiter runs that have not been fully consumed.
        EG: *foo*bar*
        '''
        self.tokens = []
        '''List of processed spans of text that will be joined to form the new `text`'''
        self.index = 0
        '''Number of chars of `text` that has been processed so far'''
        self.nesting = False
        '''Whether there is a span around a processed one, so that the text has to be processed again'''


class GFMItalicAndBoldProcessor(Extra):
    '''
    An upgraded version of the `ItalicAndBoldProcessor` that covers far more edge cases and gets close
    to Github Flavoured Markdown compliance.
    '''
    name = 'gfm-italic-and-bold-processor'
    order = (Stage.ITALIC_AND_BOLD,), tuple()

    def run(self, text: str):
        nesting = True
        orig_text = ""
        while nesting and orig_text != _hash_text(text):
            orig_text = _hash_text(text)
            text, nesting = self._run_once(text)

        return text

    def _run_once(self, text: str) -> Tuple[str, bool]:
        '''
        Returns:
            The text with its spans processed, and whether it has to be processed again
        '''
        runs = _DelimiterRuns()

        delim_runs_iter = re.finditer(r'(\*+|_+)', text)
        next_delim_run = self._next_run(delim_runs_iter)

        while next_delim_run:
            delim_run, left, right = next_delim_run
            next_delim_run = self._next_run(delim_runs_iter)

            opens = runs.opens[delim_run.group(1)[0]]
            open = self._find_open(opens, delim_run) if right else None

            # if not a closing run, or there are no opens to consume
            if open is None:
                # if it can also be an opening run
                if left:
                    opens.append(delim_run)
                continue

            if open.start() < runs.index:
                # this happens with things like `*(**foo**)*`. We process LTR so the strong gets
                # processed first (since that has the first closing delimiter). We now have
                # `*(<strong>foo</strong>)*` and now we get round to processing the em.
                # It's hard compare the match (against the original text var) to the processed text
                # so it's easier to just note down that nesting is detected and re-run the loop
                runs.nesting = True
                continue

            self._close_run(runs, open, delim_run, left, next_delim_run)

        if runs.index < len(text):
            runs.tokens.append(text[runs.index:])

        return ''.join(runs.tokens), runs.nesting

    def _find_open(self, opens: List[re.Match[str]], close: re.Match[str]) -> Optional[re.Match[str]]:
        # grab the open run. If it crosses a span, keep looking backwards
        while opens and self.body_crosses_span_borders(opens[-1], close):
            opens.pop(-1)
        return opens.pop(-1) if opens else None

    def _close_run(self, runs: _DelimiterRuns, open: re.Match[str], delim_run: re.Match[str], left, next_delim_run):
        '''Processes the span between an opening and a closing run, or leaves both for later'''
        syntax = delim_run.group(1)
        opens = runs.opens[syntax[0]]
        unused_opens = runs.unused_opens[syntax[0]]
        unused_closes = runs.unused_closes[syntax[0]]

        # if the opening run was joined to a previous closing run (eg: **strong***em*)
        # then re-use that previous closing run, but ignore the part that was used to
        # close the previous emphasis
        open_offset = unused_opens.pop(open, 0)
        open_syntax = open.group(1)[open_offset:]

        middle = None

        # if the delimiter runs don't match then we need to figure out how to resolve this
        if open_syntax != syntax:
            has_middle = self.has_middle(open, delim_run, opens, unused_opens, unused_closes)

            if has_middle is not False:
                middle = has_middle[1]
                if has_middle[0] != open:
                    # only re-assign and re-calc opening offsets if that run HAS changed
                    open = has_middle[0]
                    open_offset = unused_opens.pop(open, 0)
                    open_syntax = open.group(1)[open_offset:]
            elif not self.should_process_imbalanced_delimiter_runs(open, delim_run, unused_opens, next_delim_run):
                # if we shouldn't process them now, save these opens for a future pass
                unused_opens[open] = open_offset
                opens.append(open)
                if left:
                    unused_opens[delim_run] = 0
                    opens.append(delim_run)
                else:
                    unused_closes.append(delim_run)
                return

        # add all the text leading up to the opening delimiter
        runs.tokens.append(delim_run.string[runs.index: open.start() + open_offset])

        span, close_syntax_used_chars = self.process_span(
            open, delim_run, middle,
            open_syntax=open_syntax, close_syntax=syntax
        )
        runs.tokens.extend(span)
        self._use_up_close(runs, delim_run, open_syntax, close_syntax_used_chars)

    def _use_up_close(
        self, runs: _DelimiterRuns, delim_run: re.Match[str], open_syntax: str, used_chars: Optional[int]
    ):
        syntax = delim_run.group(1)
        opens = runs.opens[syntax[0]]

        if used_chars is None:
            used_chars = len(syntax)
        elif used_chars < len(syntax):
            # if we didn't use up the entire closing delimiter, mark it as unused
            runs.unused_opens[syntax[0]][delim_run] = used_chars
            opens.append(delim_run)
        elif used_chars < len(open_syntax) and opens:
            # if we skipped an open before, perhaps it wasn't a close at the time but now is?
            # eg: *a->***b**
            prev_open = opens[-1]
            prev_open_syntax = prev_open.group(1)
            if len(prev_open_syntax) >= (len(open_syntax) - used_chars):
                runs.nesting = True

        # Move index to end of the used delim run
        runs.index = delim_run.start() + used_chars

    def process_span(
            self, open: re.Match[str], close: re.Match[str],
            middle: Optional[re.Match[str]] = None,
            open_syntax: Optional[str] = None,
            close_syntax: Optional[str] = None
        ) -> Tuple[List[str], Optional[int]]:
        '''
        Args:
            open: the match against the opening delimiter run
            close: the match against the closing delimiter run
            middle: an optional delimiter run in the middle of the span
            open_syntax: the string of the opening delimiter run. If omitted `open.group(1)` will be used.
                Useful if there are characters in the delimiter run that need to be skipped
            close_syntax: the string of the opening delimiter run. If omitted `close.group(1)` will be used.
                Useful if there are characters in the delimiter run that need to be skipped

        Returns:
            A list of processed tokens, and then the number of chars from the closing syntax that were
            consumed. If the latter item is None, then assume all chars were consumed
        '''
        open_syntax = open_syntax or cast(str, open.group(1))
        middle_syntax = middle.group(1) if middle else ''
        close_syntax = close_syntax or cast(str, close.group(1))

        # calculate what em type the inner and outer emphasis is
        outer_syntax_length = len(min(open_syntax, close_syntax))
        inner_syntax_length = len(min(max(open_syntax, close_syntax), middle_syntax)) if middle else 0

        tokens = [
            # add anything from the opening syntax that will not be consumed
            # eg: **one*
            open_syntax[:-(outer_syntax_length + inner_syntax_length)],
            # add opening tags
            '<em>' * (outer_syntax_length % 2),
            '<strong>' * (outer_syntax_length // 2)
        ]

        if middle:
            tokens.extend(self._process_middle(open, close, middle, open_syntax, close_syntax))
        else:
            # if no middle em then it's easy. Just add the whole text body
            tokens.append(close.string[open.end(): close.start()])

        # now add closing tags
        tokens.append(
            ('</strong>' * (outer_syntax_length // 2))
            + ('</em>' * (outer_syntax_length % 2))
        )

        # figure out how many chars from the closing delimiter we've actually used
        close_delim_chars_used = outer_syntax_length
        if middle and open_syntax < close_syntax:
            # if there's a middle part and it's right-aligned then add that on
            close_delim_chars_used += inner_syntax_length

        return tokens, close_delim_chars_used


    @staticmethod
    def _process_middle(
        open: re.Match[str], close: re.Match[str], middle: re.Match[str], open_syntax: str, close_syntax: str
    ) -> List[str]:
        # if there is a middle em (eg: ***abc*def**) then do some wrangling to figure
        # out where to put the opening/closing inner tags depending on the size of the
        # opening delim run
        inner_tag = 'strong' if len(middle.group(1)) == 2 else 'em'
        left_part = close.string[open.end(): middle.start()]
        right_part = close.string[middle.end(): close.start()]

        if open_syntax > close_syntax:
            return [f'<{inner_tag}>', left_part, f'</{inner_tag}>', right_part]
        end_tag = f'</{inner_tag}>' if open_syntax < close_syntax else ''
        return [left_part, f'<{inner_tag}>', right_part, end_tag]

    def has_middle(
        self, open: re.Match[str], close: re.Match[str], opens: List[re.Match[str]],
        unused_opens: Dict[re.Match[str], int], unused_closes: List[re.Match[str]]
    ) -> Union[Tuple[re.Match[str], Optional[re.Match[str]]], Literal[False]]:
        '''
        Check if an emphasis span has a middle delimiter run, which may change the outer tags

        Args:
            open: the current opening delimiter run
            close: the closing delimiter run
            opens: a list of all opening delimiter runs in the text
            unused_opens: a mapping of unused opens within the text to their offset values
            unused_closes: a list of unused closes within the text

        Returns:
            False if there is no middle run. Otherwise, a tuple of the new opening run and the optional
            middle span. The middle span may be None if it is invalid
        '''
        open_offset = unused_opens.get(open, 0)
        open_syntax = open.group(1)[open_offset:]

        syntax = close.group(1)

        if open_syntax < syntax and opens:
            # expand the em span to the left, meaning we're covering additional chars.
            # check we don't cross an existing span border
            if self.body_crosses_span_borders(opens[-1], open):
                return False

            middle = open

            open = opens.pop(-1)
            open_offset = unused_opens.pop(open, 0)
            open_syntax = open.group(1)[open_offset:]

            if open_syntax == syntax:
                # if it turns out the previous open is a perfect match then ignore the middle part
                # eg: **foo*bar**
                middle = None
        elif open_syntax > syntax and unused_closes:
            # check if there is a previous closing delim run in the current body
            # since this is already within the body we don't need to do a cross-span border check
            # as we're not expanding into new ground and that is covered later
            middle = next((i for i in unused_closes if open.end() < i.start() < close.start()), None)
        else:
            return False

        return open, middle

    def should_process_imbalanced_delimiter_runs(
        self, open: re.Match[str], close: re.Match[str],
        unused_opens: Dict[re.Match[str], int],
        next_delim_run: Optional[Tuple[re.Match[str], Optional[re.Match[str]], Optional[re.Match[str]]]] = None
    ):
        '''
        Check if an imbalanced delimiter run should be consumed now, or left for a later pass

        Args:
            open: the opening delimiter run
            close: the closing delimiter run
            unused_opens: a mapping of unused opens within the text to their offset values
            next_delim_run: the next delimiter run after the closing run
        '''
        # if no delimiter run after then close span immediately
        if next_delim_run is None:
            return True

        open_offset = unused_opens.get(open, 0)
        open_syntax = open.group(1)[open_offset:]
        syntax = close.group(1)

        if open_syntax < syntax and len(syntax) >= 3:
            # if closing syntax is bigger and its >= three long then focus on closing any
            # open em spans
            return True

        em_type = syntax[0]
        next_delim_run_syntax = next_delim_run[0].group(1)
        # if next run is of a different syntax
        if next_delim_run_syntax[0] != em_type:
            return True

        left, right = self.delimiter_left_or_right(close)

        # if the next run is not an opener and won't consume this run
        if next_delim_run[1]:
            return False

        if open_syntax < syntax:
            # if this run can be an opener, but the next run won't close both of them
            return bool(left and (
                not next_delim_run[2]
                or next_delim_run_syntax < open_syntax + syntax
            ))

        # if this run can be a closer, but the next run is not a fresh opener
        # if the next run is not a closer
        # Otherwise there are no unused opens or closes to use up and this is just imbalanced.
        # mark as unused and leave for later processing
        return bool(open_syntax > syntax and right and not next_delim_run[2])

    def delimiter_left_or_right(self, delim_run: re.Match[str]):
        '''
        Determine if a delimiter run is left or right flanking

        Returns:
            Tuple of bools that mean left and right flanking respectively
        '''
        run = delim_run.string[max(0, delim_run.start() - 1): delim_run.end() + 1]

        return self._delimiter_left_or_right(run, delim_run.group(1))

    @functools.lru_cache(maxsize=512)
    def _delimiter_left_or_right(self, run: str, syntax: str):
        '''
        Cached version of `delimiter_left_or_right` that massively speeds things up when dealing
        with many repetetive delimiter runs - eg: in a ReDoS scenario
        '''
        syntax_re = syntax.replace('*', r'\*')

        left = (
            # not followed by whitespace
            re.match(r'.*%s\S' % syntax_re, run, re.S)
            and (
                # either not followed by punctuation
                re.match(r'.*%s[\s\w]' % syntax_re, run, re.S)
                # or followed by punct and preceded by punct/whitespace
                or re.match(r'(^|[\s\W])%s([^\s\w]|$)' % syntax_re, run, re.S | re.M)
            )
        )

        right =  (
            # not preceded by whitespace
            re.match(r'\S%s.*' % syntax_re, run, re.S)
            and (
                # either not preceded by punct
                re.match(r'[\s\w]%s.*' % syntax_re, run, re.S)
                # or preceded by punct and followed by whitespace or punct
                or re.match(r'[^\s\w]%s(\s|[^\s\w]|$)' % syntax_re, run, re.S | re.M)
            )
        )

        return left, right

    def body_crosses_span_borders(self, open: re.Match[str], close: re.Match[str]):
        '''
        Checks if the body of an emphasis crosses a span border

        Args:
            open: the opening delimiter run
            close: the closing delimiter run

        Returns:
            True if the emphasis crosses a span border (invalid). False if not
        '''
        text = open.string[open.end(): close.start()]
        if len(text) < 7:
            # 7 chars min is needed for '</a><a>'
            return False
        return self._body_crosses_span_borders(text)

    @functools.lru_cache(maxsize=64)
    def _body_crosses_span_borders(self, text: str):
        '''Cached version of `body_crosses_span_borders`'''
        for tag in set(re.findall(rf'</?({self.md._span_tags})', text)):
            if not self.md._tag_is_closed(tag, text):
                return True

        return False

    def _next_run(self, delim_runs_iter: Iterator[re.Match[str]]):
        '''
        Gets the next delimiter run from an iterator of delimiter runs

        Returns:
            A tuple containing the run, and matches dictating whether it is left or right flanking
            respectively. Returns nothing if no valid runs left
        '''
        try:
            while True:
                delim_run = next(delim_runs_iter)
                left, right = self.delimiter_left_or_right(delim_run)
                if left or right:
                    return (delim_run, left, right)
        except StopIteration:
            return

    def test(self, text: str):
        return text.count('*') > 1 or text.count('_') > 1
