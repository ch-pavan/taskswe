"""Texts for the comparison of two versions. The word zebra stands wherever a text can stand, so that a change to one method can be seen in the result."""
import random
from pathlib import Path

CASES = next(p for p in (Path(__file__).parent / f / "test/tm-cases" for f in ("app", "old")) if p.exists())
PIECES = [
    "# zebra one #\n", "zebra two\n=========\n", "zebra *three*\n---\n", "## zebra [link](http://a.b/zebra_c 'x') `zebra`\n", "## zebra one\n", "###### zebra six\n", "#zebra hash\n",
    '<h2 id="zebra">zebra html</h2>\n', "<h3>zebra <em>html</em></h3>\n", '<h2 class="a">zebra one</h2>\n',
    "zebra *em* **strong** ***both*** _em_ __strong__ zebra_mid_word and zebra__x__y\n", "*(**zebra**)* and **zebra*em*** and ***zebra** em* and **a *zebra** b*\n",
    "**zebra*zebra** *one\\* two* **zebra***em* *a->***zebra**\n", "*zebra**zebra* **zebra* _a *b_ c* ****zebra**** *a**b***c\n", "__zebra_ _zebra__ ___zebra__ em_ *[zebra*](http://a.b)\n",
    "* zebra one\n* zebra two\n    * zebra sub\n\n        zebra par\n    * other\n* zebra three\n", "1. zebra\n2. two\n\n   zebra par\n\n3. three\n", "7. zebra seven\n8. eight\n\n- zebra other\n+ zebra plus\n",
    "- [ ] zebra todo\n- [x] zebra done\n- [X] zebra\n- [y] zebra\n", "zebra par\n* cuddled zebra\n* list zebra\n", "zebra par\n1. cuddled zebra\n", "- - - zebra\n\n* * *\n\n---\n\n_ _ _\n",
    "    zebra code\n    \tzebra tab <b> & *x*\n\n    zebra more\n", "```python\nprint('zebra')  # *x*\n\nx = 1 < 2\n```\n", "```\nzebra <b>plain</b> &amp;\n```\n", "~~~\nzebra\n~~~\n",
    "- zebra\n\n    ```js\n    let zebra = 'a';\n      if (zebra) {}\n    ```\n- b\n", "```mermaid\ngraph TD; zebra-->B;\n```\n", "```wavedrom\n{ signal: [{ name: 'zebra', wave: 'p..' }] }\n```\n", "```nolang\nzebra\n````\nzebra\n```\n",
    ">>> print('zebra')\nzebra\n>>> 1\n1\n", "`zebra` and `` zebra ` tick `` and \\`zebra\\` ` <b>zebra</b> `\n", "zebra `code\nover` lines `<zebra>`\n",
    "> zebra quote\n> *more*\n>\n> > zebra nested\n\n> zebra code:\n>\n>     zebra pre\n>       deep\n", ">! zebra spoiler\n>! more zebra\n", "||zebra tg|| and ||*zebra*||\n",
    "> [!NOTE]\n> zebra note *em*\n", "> [!WARNING]\n>\n> zebra warning\n", ".. note:: zebra Title\n   zebra body *em*\n\n       zebra code\n\n.. Admonition::\n   zebra\n",
    "[zebra](http://a.b/zebra_x_*y*) [t](<http://a.b/ze bra> \"zebra *t*\") [r][zebra] [Zebra][] [zebra] [none][nope]\n\n[zebra]: http://a.b/zebra?x=1&y=2  \"zebra title\"\n",
    "![zebra *alt*](/img/zebra_1.png 'zebra \"q\"') ![z][pic] [![zebra](a.png)](b.md) [in [zebra] out](c.md#zebra)\n\n[pic]: <pic.png>\n    (zebra pic)\n",
    "[zebra](page.md?x=1#y) [d][mdref] [u](javascript:alert('zebra')) [t](tel:123) [m](mailto:zebra@a.b) [q](ftp://a.b) [#](#zebra)\n\n[mdref]: other.md#zebra\n", "[a](b(zebra)c) [a](b \"zebra\" ) [zebra](\n) []() [zebra][no\n",
    "![i](data:image/png;base64,iVBOR+/=) ![i](data:text/html;base64,zebra) [x](http://a.b/&quot;zebra)\n", "[[Zebra Page]] and [[zebra-other page]] and `[[zebra]]`\n",
    "<http://zebra.example/a_b*c> <zebra@example.com> <mailto:zebra@example.com> http://zebra.example/plain <ftp://zebra>\n",
    "zebra note[^1] and [^zebra] again[^1] and [^none]\n\n[^1]: zebra foot *em*\n\n    second zebra par\n\n[^zebra]:\n    zebra on the next line[^1]\n",
    "| zebra | *b* | c |\n|:------|:---:|--:|\n| zebra | `a|b` | 3 |\n| \\| zebra | x |\n| a | b | c | zebra |\n", "zebra | b\n--- | ---\nzebra *x* | <b>y</b>\n", "||*Zebra*||*b*||\n||zebra||`c`||\n|| a || zebra ||\n",
    "~~zebra~~ --zebra-- ~~*a*~~\n", "zebra \"quoted\" and 'single' it's 'tis... -- --- `\"zebra\"` <b title=\"zebra\">\"x\"</b>\n",
    "zebra line one  \nzebra two\nzebra three\\\nzebra four\n", "zebra & &amp; &lt; &#38; AT&T \\& \\&amp; 4 < 5 > 3 <zebra a < b\n", "\\* zebra \\_ \\# \\[ \\< \\\\ \\\\* \\>\n",
    "<div>\nzebra <b>block</b>\n<div>\n  zebra inner\n</div>\n</div>\n", "<div markdown=\"1\">zebra *md*\n\n* a\n</div>\n", "<section markdown>\n# zebra in html\n</section>\n", "<p>zebra\n*p*</p>\n\n<hr />\n\n<hr class=\"zebra\">\n",
    "<article>\nzebra\n<section>\n*zebra* in a section\n</section>\n</article>\n", "<details><summary>zebra</summary>\n\n*zebra* detail\n\n</details>\n", "<aside>\n    <nav>\n    zebra\n    </nav>\n</aside>\n", "<ul>\n<li>zebra</li>\n</ul>\nzebra after\n",
    "<!-- zebra comment -->\n", "zebra <!-- *inline* zebra --> text\n", "  <!-- zebra\n\nindented -->  \n", "\\<!-- <b>zebra</b> -->\n", "<!-- open zebra\n", "<?zebra pi?>\n\n<xi:include href=\"zebra.md\"/>\n",
    "<a href=\"zebra_x\"\n>zebra *span*</a>\n", "<b onclick=\"x\">zebra</b> <i>*zebra*</i> <br/> <zebra>x</zebra>\n", "<pre><code>zebra *x*\n\n  <b>y</b></code></pre>\n", "<script>\nvar zebra = '*a*';\n</script>\n", "<span>\nzebra *in*\n</span>\n", "`<b>` zebra <b\nx=\"`a`\"> `<i>`\n",
    "[#zebra Figure @fig1 zebra caption] see [@fig1] and [@none]\n\n[#zebra Next @fig2]\n", "zebra :smile: and :zebra_face: :nope:\n", "zebra $a_1 + b^2$ and $$\\frac{zebra}{2}$$\n", "bug 12 and zebra bug 13, [bug 14](x) [see bug 15] \"\"\"bug 16\"\"\" `bug 17` <http://bug 18>\n",
    "\tzebra tab\n\n \t zebra \t mixed\n", "zebra\r\nwindows\r\n\r\nzebra\rmac\n", "zebra   \n   \n\t\nzebra ünï → 漢字\n", "zebra md5-0123456789abcdef0123456789abcdef and {(#HTML#)} [HTML_REMOVED]\n", "",
]
HEADS = [
    "", "", "", "---\ntitle: zebra\ntext: >\n  zebra long\n  more\nlist:\n  - zebra\n  - b\nempty:\n---\n", "title: zebra\nother: b: c\n\n",
    "---\nnested:\n    - zebra: one\n    -\n        - zebra inner\n        - b\n    - >\n        zebra folded\n    - last\ndict:\n    a: zebra\n    b:\n        c: zebra\n        d:\n            - x\n            - zebra\n---\n",
    "---\nzebra, no end\n", "---\nno colon zebra\n---\n", "one:\n\ttwo: zebra\n\tthree:\n\t\t- zebra\n\n",
    "<!-- -*- markdown-extras: toc=2, tables,footnotes demote-headers=x; Mode: zebra -*- -->\n", "-*- zebra -*-\n", "-*- broken; markdown-extras: strike; a: \"zebra\" -*-\n",
]
TAILS = ["", "", "", "\n<!--\nLocal Variables:\nmarkdown-extras: tables, header-ids\nzebra: \"quoted\"\nlong: a \\\n  b \\\n  zebra\nno colon\nEnd:\n-->\n", "\n# Local Variables: #\n# markdown-extras: toc #\n# End: #\n", "\n# Local Variables: #\n# mode: zebra\n# End: #\n", "\n# Local Variables:\nmode: zebra\n# End:\n"]
PATTERNS = '[(re.compile(r"bug\\s+(\\d+)", re.I), r"http://bugs.example/zebra_id=\\1*"), (re.compile("zebra-(\\\\w+)"), lambda m: "/z/" + m.group(1))]'
EXTRAS = {  # name: the settings to choose from, as Python
    "admonitions": ["None"], "alerts": ["None"], "breaks": ["None", '{"on_newline": True}', '{"on_backslash": True}', '{"on_newline": True, "on_backslash": True}'], "break-on-newline": ["None"],
    "code-friendly": ["None"], "cuddled-lists": ["None"], "demote-headers": ["1", "4"], "emojis": ["None", '{"language": "de"}'],
    "fenced-code-blocks": ["None", "None", '{"cssclass": "zebra"}', '{"linenos": True}'], "footnotes": ["None"],
    "header-ids": ["None", '"pre"', '{"mixed": True}', '{"strip-syntax": True}', '{"mixed": True, "prefix": "zebra", "reset-count": False}'], "highlightjs-lang": ["None"],
    "html-classes": ['{"p": "zebra", "ul": "u", "ol": "o", "table": "t", "thead": "h", "pre": "p", "code": "c", "img": "i"}', "None"], "latex": ["None"], "link-shortrefs": ["None"],
    "markdown-in-html": ["None"], "markdown-file-links": ["None", '{"link_defs": False}', '{"tags": ["a", "img"], "ref": True}'], "mermaid": ["None"], "metadata": ["None"],
    "middle-word-em": ["None", "False", '{"allowed": False}', '{"allowed": True}'], "nofollow": ["None"], "numbering": ["None"], "pyshell": ["None"], "smarty-pants": ["None"], "spoiler": ["None"], "strike": ["None"],
    "tables": ["None"], "tag-friendly": ["None"], "target-blank-links": ["None"], "task_list": ["None"], "tg-spoiler": ["None"], "toc": ["None", '{"depth": 2}', '{"prepend": True}'],
    "underline": ["None"], "wavedrom": ["None", '{"prefer_embed_svg": False}'], "wiki-links": ["None", '{"base_url": "/zebra/", "end_url": ".html", "html_class": "w"}'], "wiki-tables": ["None"], "xml": ["None"],
}
OTHER = {"safe_mode": ['"escape"', '"replace"', "True"], "html4tags": ["True"], "tab_width": ["2", "8"], "use_file_vars": ["True"], "footnote_title": ['"zebra %d"', '"no number"'], "footnote_return_symbol": ['"^"'], "cli": ["True"], "link_patterns": [PATTERNS]}


def cases():
    """the test cases of the project, as (text, options)"""
    out = []
    for p in sorted(CASES.glob("*.text")):
        opts = p.with_suffix(".opts")
        out.append([p.read_text(encoding="utf-8"), opts.read_text() if opts.exists() else ""])
    return out


def settings(rng, chance=0.35, without=()):
    out = [f'"extras": {{{", ".join(f"{name!r}: {rng.choice(values)}" for name, values in EXTRAS.items() if name not in without and rng.random() < chance)}}}']
    out += [f'"{name}": {rng.choice(values)}' for name, values in OTHER.items() if rng.random() < 0.15]
    return "{" + ", ".join(out) + "}"


def text(rng, size):
    parts = [rng.choice(PIECES) for _ in range(size)]
    return rng.choice(HEADS) + rng.choice(["\n", "\n", "\n", ""]).join(parts) + rng.choice(TAILS)


def documents(seed):
    """every test case as it is, and new texts with all kinds of settings"""
    rng, given = random.Random(seed), cases()
    out = list(given)
    out += [[piece, "{" + f'"extras": {{{", ".join(f"{name!r}: {values[0]}" for name, values in EXTRAS.items())}}}, "safe_mode": {mode}, "link_patterns": {PATTERNS}' + "}"] for piece in PIECES for mode in ("None", '"escape"', '"replace"')]
    out += [[text(rng, rng.randint(1, 8)), settings(rng, rng.choice([0.1, 0.35, 0.7]))] for _ in range(700)]
    out += [["\n".join(rng.choice(given)[0] for _ in range(rng.randint(1, 3))), settings(rng, rng.choice([0.1, 0.35, 0.7]))] for _ in range(300)]
    return out


def few(seed, size, chance=0.5):
    rng = random.Random(f"few {seed}")
    pieces = rng.sample(PIECES, len(PIECES))
    out = []
    while pieces:  # every piece is in there once
        out.append([rng.choice(HEADS) + "\n".join(pieces[:size]) + rng.choice(TAILS), settings(rng, chance)])
        pieces = pieces[size:]
    return out


SIGNS = {  # what a text needs so that this extra does something
    "admonitions": "::", "alerts": "[!", "breaks": "  \n", "code-friendly": "_", "emojis": ":smile:", "fenced-code-blocks": "```", "latex": "$", "link-patterns": "bug", "markdown-in-html": "markdown", "markdown-file-links": ".md",
    "mermaid": "```", "middle-word-em": "_mid_", "numbering": "@fig", "pyshell": ">>>", "smarty-pants": '"', "strike": "~~", "tables": "---|", "tg-spoiler": "||", "underline": "--", "wavedrom": "```", "wiki-links": "[[", "wiki-tables": "||",
}


def alone():
    """for every extra, the texts that need it, with this extra as the only one"""
    out = []
    for name, sign in SIGNS.items():
        opts = '{"extras": {%r: %s}}' % (name, {"middle-word-em": "False", "link-patterns": PATTERNS}.get(name, "None"))
        out.append(["\n".join(p for p in PIECES if sign in p), opts])
        out.append(["```wavedrom\n{ signal: [{ name: 'zebra', wave: 'p..' }] }\n```\n" if name == "wavedrom" else "\n".join(p for p in PIECES if sign in p and "```" not in p), opts])
    return out
