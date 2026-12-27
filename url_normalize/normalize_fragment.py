"""URL fragment normalization."""

from __future__ import annotations

import re

from ._encoding import quote, unquote

# Fragments can embed syntax parsed before percent-decoding, including
# unreserved ASCII characters (e.g. "-", "~" and the letters in "text=").
FRAGMENT_ASCII_ESCAPE_RE = re.compile(r"(%[0-7][0-9A-Fa-f])")


def _without_text_directives(fragment: str) -> str:
    """Match literal directive names and separators before percent-decoding."""
    anchor, _, directives = fragment.partition(":~:")
    if "text=" not in directives:
        return fragment
    remaining = [
        field for field in directives.split("&") if not field.startswith("text=")
    ]
    return f"{anchor}:~:{'&'.join(remaining)}" if any(remaining) else anchor


def normalize_fragment(fragment: str, *, strip_text_fragment: bool = False) -> str:
    """Normalize fragment part of the url.

    Params:
        fragment : string : url fragment, e.g., 'fragment'
        strip_text_fragment : bool : remove text highlights, keeping the anchor

    Returns:
        string : normalized fragment data.

    Notes:
        According to RFC 3986, the following characters are allowed in a fragment:
        fragment    = *( pchar / "/" / "?" )
        pchar       = unreserved / pct-encoded / sub-delims / ":" / "@"
        unreserved  = ALPHA / DIGIT / "-" / "." / "_" / "~"
        sub-delims  = "!" / "$" / "&" / "'" / "(" / ")" / "*" / "+" / "," / ";" / "="
        Preserve these literal characters and existing ASCII escapes so embedded
        routing and text-directive syntax is not activated or deactivated.
        Non-ASCII text retains the usual UTF-8 and NFC normalization.

    """
    if strip_text_fragment:
        fragment = _without_text_directives(fragment)
    return "".join(
        part.upper() if index % 2 else quote(unquote(part), safe="~!$&'()*+,;=:@/?")
        for index, part in enumerate(FRAGMENT_ASCII_ESCAPE_RE.split(fragment))
    )
