"""Scheme-specific normalization rules, kept independent of each other."""

import re

DEFAULT_PORT = {
    "ftp": "21",
    "gopher": "70",
    "http": "80",
    "https": "443",
    "news": "119",
    "nntp": "119",
    "snews": "563",
    "snntp": "563",
    "telnet": "23",
    "ws": "80",
    "wss": "443",
}

# Repair authority slashes and require a host for these schemes.
AUTHORITY_SCHEMES = frozenset({"http", "https", "ftp", "ftps", "ws", "wss"})

# https://url.spec.whatwg.org/#special-scheme
SPECIAL_SCHEMES = frozenset({"http", "https", "ftp", "file", "ws", "wss"})
PATH_NORMALIZATION_SCHEMES = SPECIAL_SCHEMES | {""}
EMPTY_PATH_SCHEMES = SPECIAL_SCHEMES

# https://url.spec.whatwg.org/#windows-drive-letter
WINDOWS_DRIVE_LETTER = re.compile(r"[A-Za-z][:|]")


def looks_like_host_port(scheme: str, rest: str, default_scheme: str = "") -> bool:
    """Identify a bare dotted host or localhost followed by a decimal port."""
    if "." not in scheme and scheme.lower() != "localhost":
        return False
    if default_scheme in SPECIAL_SCHEMES:
        rest = rest.partition("\\")[0]
    return bool(re.match(r"[0-9]+\s*(?:[/?#]|$)", rest))
