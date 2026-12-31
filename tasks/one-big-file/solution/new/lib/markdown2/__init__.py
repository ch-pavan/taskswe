#!/usr/bin/env python
# Copyright (c) 2012 Trent Mick.
# Copyright (c) 2007-2008 ActiveState Corp.
# License: MIT (http://www.opensource.org/licenses/mit-license.php)

r"""A fast and complete Python implementation of Markdown.

[from http://daringfireball.net/projects/markdown/]
> Markdown is a text-to-HTML filter; it translates an easy-to-read /
> easy-to-write structured text format into HTML.  Markdown's text
> format is most similar to that of plain text email, and supports
> features such as headers, *emphasis*, code blocks, blockquotes, and
> links.
>
> Markdown's syntax is designed not as a generic markup language, but
> specifically to serve as a front-end to (X)HTML. You can use span-level
> HTML tags anywhere in a Markdown document, and you can use block level
> HTML tags (like <div> and <table> as well).

Module usage:

    >>> import markdown2
    >>> markdown2.markdown("*boo!*")  # or use `html = markdown_path(PATH)`
    u'<p><em>boo!</em></p>\n'

    >>> markdowner = Markdown()
    >>> markdowner.convert("*boo!*")
    u'<p><em>boo!</em></p>\n'
    >>> markdowner.convert("**boom!**")
    u'<p><strong>boom!</strong></p>\n'

This implementation of Markdown implements the full "core" syntax plus a
number of extras (e.g., code syntax coloring, footnotes) as described on
<https://github.com/trentm/python-markdown2/wiki/Extras>.
"""

from ._version import __author__, __version__, __version_info__
from .cli import _NoReflowFormatter, _test, cmdln_desc, main
from .converter import Markdown, markdown, markdown_path, MarkdownWithExtras
from .dedent import _dedent, _dedentlines
from .emphasis import GFMItalicAndBoldProcessor, ItalicAndBoldProcessor
from .errors import MarkdownError
from .extra import Extra
from .hashing import (
    _AMPERSAND_BODY_RE,
    _AMPERSAND_RE,
    _ESCAPED_AMPERSAND_RE,
    _hash_text,
    g_escape_table,
    SECRET_SALT,
)
from .helpers import (
    _curry,
    _hr_tag_re_from_tab_width,
    _html_escape_url,
    _memoized,
    _regex_from_encoded_pattern,
    _slugify,
    _slugify_hyphenate_re,
    _slugify_strip_re,
    _xml_encode_email_char_at_random,
    _xml_escape_attr,
    _xml_oneliner_re_from_tab_width,
)
from .link_processor import _LinkProcessorExtraOpts, LinkProcessor
from .logger import DEBUG, log
from .marks import mark_stage
from .options import _extras_dict, _extras_param, _link_patterns, _safe_mode, DEFAULT_TAB_WIDTH
from .result import calculate_toc_html, UnicodeWithAttrs
from .stages import Stage
from . import extras

# Every extra has a file of its own in `extras`. What these files define can be imported from here as well
globals().update(extras.load())
