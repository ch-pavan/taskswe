"""The command line"""

from __future__ import annotations

import argparse
import doctest
import html
import importlib
import logging
import pkgutil
import re
import sys
from os.path import abspath, dirname, exists, join
from subprocess import PIPE, Popen
from typing import Optional, TYPE_CHECKING

from ._version import __version__
from .converter import Markdown, markdown
from .errors import MarkdownError
from .helpers import _regex_from_encoded_pattern
from .logger import log
from .options import parse_extras

if TYPE_CHECKING:
    from .options import _extras_dict

cmdln_desc = """A fast and complete Python implementation of Markdown, a
text-to-HTML conversion tool for web writers.

Supported extra syntax options (see -x|--extras option below and
see <https://github.com/trentm/python-markdown2/wiki/Extras> for details):

* admonitions: Enable parsing of RST admonitions.
* breaks: Control where hard breaks are inserted in the markdown.
  Options include:
  - on_newline: Replace single new line characters with <br> when True
  - on_backslash: Replace backslashes at the end of a line with <br>
* break-on-newline: Alias for the on_newline option in the breaks extra.
* code-friendly: Disable _ and __ for em and strong.
* cuddled-lists: Allow lists to be cuddled to the preceding paragraph.
* emojis: add emoji support using emoji codes
* fenced-code-blocks: Allows a code block to not have to be indented
  by fencing it with '```' on a line before and after. Based on
  <http://github.github.com/github-flavored-markdown/> with support for
  syntax highlighting.
* footnotes: Support footnotes as in use on daringfireball.net and
  implemented in other Markdown processors (tho not in Markdown.pl v1.0.1).
* header-ids: Adds "id" attributes to headers. The id value is a slug of
  the header text. With `{"strip-syntax": True}`, the slug is made from the
  rendered header, so link URLs, image paths, inline HTML tags and emphasis
  markers are left out of it.
* highlightjs-lang: Allows specifying the language which used for syntax
  highlighting when using fenced-code-blocks and highlightjs.
* html-classes: Takes a dict mapping html tag names (lowercase) to a
  string to use for a "class" tag attribute. Currently only supports "img",
  "table", "thead", "pre", "code", "ul" and "ol" tags. Add an issue if you require
  this for other tags.
* link-patterns: Auto-link given regex patterns in text (e.g. bug number
  references, revision number references).
* link-shortrefs: allow shortcut reference links, not followed by `[]` or
  a link label.
* markdown-file-links: Replace links to `.md` files with `.html` links
* markdown-in-html: Allow the use of `markdown="1"` or simply a `markdown` boolean
  attribute in a block HTML tag to have markdown processing be done on its
  contents. Similar to
  <http://michelf.com/projects/php-markdown/extra/#markdown-attr> but with
  some limitations.
* metadata: Extract metadata from a leading '---'-fenced block.
  See <https://github.com/trentm/python-markdown2/issues/77> for details.
* middle-word-em: Allows or disallows emphasis syntax in the middle of words,
  defaulting to allow. Disabling this means that `this_text_here` will not be
  converted to `this<em>text</em>here`.
* nofollow: Add `rel="nofollow"` to add `<a>` tags with an href. See
  <http://en.wikipedia.org/wiki/Nofollow>.
* numbering: Support of generic counters.  Non standard extension to
  allow sequential numbering of figures, tables, equations, exhibits etc.
* pyshell: Treats unindented Python interactive shell sessions as <code>
  blocks.
* smarty-pants: Replaces ' and " with curly quotation marks or curly
  apostrophes.  Replaces --, ---, ..., and . . . with en dashes, em dashes,
  and ellipses.
* spoiler: A special kind of blockquote commonly hidden behind a
  click on SO. Syntax per <http://meta.stackexchange.com/a/72878>.
* strike: text inside of double tilde is ~~strikethrough~~
* tag-friendly: Requires atx style headers to have a space between the # and
  the header text. Useful for applications that require twitter style tags to
  pass through the parser.
* tables: Tables using the same format as GFM
  <https://help.github.com/articles/github-flavored-markdown#tables> and
  PHP-Markdown Extra <https://michelf.ca/projects/php-markdown/extra/#table>.
* toc: The returned HTML string gets a new "toc_html" attribute which is
  a Table of Contents for the document. (experimental)
* wiki-links: Wiki-style `[[Page Name]]` links. The generated URL and CSS class
  can be configured via the "base_url", "end_url", "html_class" and "build_url"
  options.
* wiki-tables: Google Code Wiki-style tables. See
  <http://code.google.com/p/support/wiki/WikiSyntax#Tables>.
* wavedrom: Support for generating Wavedrom digital timing diagrams
* xml: Passes one-liner processing instructions and namespaced XML tags.
"""


# ---- mainline
class _NoReflowFormatter(argparse.RawDescriptionHelpFormatter):
    """An argparse formatter that does NOT reflow the description."""

    def format_description(self, description):
        return description or ""


def _test():
    # Every module has its own examples. Some of them use `Markdown` without importing it
    package = importlib.import_module(__package__)
    names = [m.name for m in pkgutil.walk_packages(package.__path__, f'{__package__}.')]
    for module in [package, *(importlib.import_module(n) for n in names if not n.endswith('__main__'))]:
        doctest.testmod(module, extraglobs={'Markdown': Markdown})


def main(argv=None):
    if argv is None:
        argv = sys.argv
    if not logging.root.handlers:
        logging.basicConfig()

    opts = _build_parser().parse_args()
    log.setLevel(opts.log_level)

    if opts.self_test:
        return _test()

    extras = None
    if opts.extras:
        extras = parse_extras(e for s in opts.extras for e in re.split("[,;: ]+", s))

    link_patterns = None
    if opts.link_patterns_file:
        link_patterns = _read_link_patterns(opts.link_patterns_file)

    _convert_paths(opts, extras, link_patterns)


def _convert_paths(opts: argparse.Namespace, extras: Optional[_extras_dict], link_patterns: Optional[list]):
    for i, path in enumerate(opts.paths or ['-']):
        text = _read(path, opts.encoding)
        if opts.compare:
            perl_html = _print_perl_html(text)
        html = markdown(text,
            html4tags=opts.html4tags,
            safe_mode=opts.safe_mode,
            extras=extras, link_patterns=link_patterns,
            use_file_vars=opts.use_file_vars,
            cli=True)
        # Append after the first path so every file's HTML is kept
        _write(html, opts.output, 'w' if i == 0 else 'a')
        if extras and "toc" in extras:
            log.debug("toc_html: " +
                str(html.toc_html.encode(sys.stdout.encoding or "utf-8", 'xmlcharrefreplace')))
        if opts.compare:
            _print_match(html, perl_html)


def _read(path: str, encoding: str) -> str:
    if path == '-':
        return sys.stdin.read()
    with open(path, 'r', encoding=encoding) as f:
        return f.read()


def _write(html: str, path: Optional[str], mode: str):
    if path:
        with open(path, mode) as f:
            f.write(html)
    else:
        sys.stdout.write(html)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="markdown2", description=cmdln_desc, usage='%(prog)s [PATHS...]',
        formatter_class=_NoReflowFormatter
    )
    parser.add_argument('--version', action='version',
                        version=f'%(prog)s {__version__}')
    parser.add_argument('paths', nargs='*',
                        help=(
                            'optional list of files to convert.'
                            'If none are given, stdin will be used'
                        ))
    parser.add_argument("-v", "--verbose", dest="log_level",
                      action="store_const", const=logging.DEBUG,
                      help="more verbose output")
    parser.add_argument("--encoding",
                      help="specify encoding of text content")
    parser.add_argument("--html4tags", action="store_true", default=False,
                      help="use HTML 4 style for empty element tags")
    parser.add_argument("-s", "--safe", metavar="MODE", dest="safe_mode",
                      help="sanitize literal HTML: 'escape' escapes "
                           "HTML meta chars, 'replace' replaces with an "
                           "[HTML_REMOVED] note")
    _add_extras_options(parser)
    parser.add_argument("--self-test", action="store_true",
                      help="run internal self-tests (some doctests)")
    parser.add_argument("--compare", action="store_true",
                      help="run against Markdown.pl as well (for testing)")
    parser.add_argument('--output', type=str, help='output to a file instead of stdout')
    parser.set_defaults(log_level=logging.INFO, compare=False,
                        encoding="utf-8", safe_mode=None, use_file_vars=False)
    return parser


def _add_extras_options(parser: argparse.ArgumentParser):
    parser.add_argument("-x", "--extras", action="append",
                      help="Turn on specific extra features (not part of "
                           "the core Markdown spec). See above.")
    parser.add_argument("--use-file-vars", action="store_true",
                      help="Look for and use Emacs-style 'markdown-extras' "
                           "file var to turn on extras. See "
                           "<https://github.com/trentm/python-markdown2/wiki/Extras>")
    parser.add_argument("--link-patterns-file",
                      help="path to a link pattern file")


def _read_link_patterns(path: str) -> list:
    link_patterns = []
    with open(path) as f:
        for i, line in enumerate(f.readlines()):
            if not line.strip():
                continue
            if line.lstrip().startswith("#"):
                continue
            try:
                pat, href = line.rstrip().rsplit(None, 1)
            except ValueError:
                raise MarkdownError("%s:%d: invalid link pattern line: %r"
                                    % (path, i+1, line))
            link_patterns.append(
                (_regex_from_encoded_pattern(pat), href))
    return link_patterns


# The folder that Markdown.pl and the tests are in, if this is a checkout of the project
_TEST_DIR = join(dirname(dirname(dirname(abspath(__file__)))), "test")


def _print_perl_html(text: str) -> str:
    print("==== Markdown.pl ====")
    p = Popen('perl %s' % join(_TEST_DIR, "Markdown.pl"), shell=True, stdin=PIPE, stdout=PIPE, close_fds=True)
    p.stdin.write(text.encode('utf-8'))
    p.stdin.close()
    perl_html = p.stdout.read().decode('utf-8')
    sys.stdout.write(perl_html)
    print("==== markdown2.py ====")
    return perl_html


def _print_match(html: str, perl_html: str):
    if exists(join(_TEST_DIR, "test_markdown2.py")):
        sys.path.insert(0, _TEST_DIR)
        from test_markdown2 import norm_html_from_html
        norm_html = norm_html_from_html(html)
        norm_perl_html = norm_html_from_html(perl_html)
    else:
        norm_html = html
        norm_perl_html = perl_html
    print("==== match? %r ====" % (norm_perl_html == norm_html))
