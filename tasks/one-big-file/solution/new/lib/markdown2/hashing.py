"""Hashes that stand for text which must not be converted any more, and the characters that need them"""

import re
from hashlib import sha256
from os import urandom

SECRET_SALT = urandom(16)


# MD5 function was previously used for this; the "md5" prefix was kept for
# backwards compatibility.
def _hash_text(s: str) -> str:
    return 'md5-' + sha256(SECRET_SALT + s.encode("utf-8")).hexdigest()[32:]


# Table of hash values for escaped characters:
g_escape_table = {ch: _hash_text(ch)
    for ch in '\\`*_{}[]()>#+-.!'}

# Ampersand-encoding based entirely on Nat Irons's Amputator MT plugin:
#   http://bumppo.net/projects/amputator/
_AMPERSAND_BODY_RE = r'#?[xX]?(?:[0-9a-fA-F]+|\w+);'
# eg: `&` or `\&`
_AMPERSAND_RE = re.compile(r'(?:\\\\)*\\?&(?!%s)' % _AMPERSAND_BODY_RE)
# eg: `\&amp;`
_ESCAPED_AMPERSAND_RE = re.compile(r'(?:\\\\)*\\&(%s)' % _AMPERSAND_BODY_RE)


def unhash(text: str, hash_table: dict[str, str]) -> str:
    # push any hashed values back, using a while loop to deal with recursive hashes
    orig_text = ''
    while orig_text != text:
        orig_text = text
        for key, substr in hash_table.items():
            text = text.replace(key, substr)
    return text
