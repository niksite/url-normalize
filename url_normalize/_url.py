"""URL input cleanup, component representation, parsing and reconstruction."""

from __future__ import annotations

import re
from typing import NamedTuple
from urllib.parse import SplitResult, urlsplit, urlunsplit

from ._schemes import WINDOWS_DRIVE_LETTER

C0_AND_SPACE = "".join(map(chr, range(0x21)))
LEADING_PADDING = re.compile(r"^[\x00-\x20\s\ufeff]+")
_AUTHORITY = re.compile(
    r"(?:(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*):)?//(?P<authority>[^/?#]*)"
)
_SCOPED_HOST = re.compile(r"\[[A-Fa-f0-9:.]+%(?P<zone>[^][/?#@]+)\]")


def _validation_authority(authority: str, scheme: str) -> str:
    """Keep credential data out of urlsplit's IPv6 and NFKC host checks."""
    userinfo, separator, host_port = authority.rpartition("@")
    if scoped := _SCOPED_HOST.match(host_port):
        # ipaddress permits a single scope separator. Mask only further %HH
        # markers in the zone, keeping all other address checks.
        start, end = scoped.span("zone")
        zone = re.sub(r"%(?=[0-9A-Fa-f]{2})", "_", scoped["zone"])
        host_port = host_port[:start] + zone + host_port[end:]
    # File URLs have no credentials in the browser URL model.
    if scheme == "file":
        return userinfo + separator + host_port
    return host_port


def _split_url(url: str) -> SplitResult:
    """Validate the host and port while preserving credentials and zone escapes."""
    authority = None
    # Plain ASCII credentials need no special handling unless they contain brackets.
    needs_mask = "[" in url or "]" in url or (not url.isascii() and "@" in url)
    if (needs_mask or url[-1:] in C0_AND_SPACE) and (match := _AUTHORITY.match(url)):
        start, end = match.span("authority")
        authority = match["authority"]
        if end == len(url):
            authority = authority.rstrip(C0_AND_SPACE)
        checked = _validation_authority(authority, (match["scheme"] or "").lower())
        url = url[:start] + checked + url[end:]
    try:
        parts = urlsplit(url)
    except ValueError:
        # Parser messages may contain the complete authority, including credentials.
        msg = "Invalid URL authority"
        raise ValueError(msg) from None
    return parts if authority is None else parts._replace(netloc=authority)


def cleanup_url_input(url: str) -> str:
    """Remove leading padding and byte order marks before URL classification."""
    url = LEADING_PADDING.sub("", url)
    # Like urlsplit, discard tabs and line breaks anywhere in the input.
    return url.replace("\t", "").replace("\r", "").replace("\n", "")


class URL(NamedTuple):
    """URL components tuple.

    A named tuple containing the parsed components of a URL:
    scheme, userinfo, host, port, path, query, and fragment.
    Flags record the presence of the authority, query and fragment delimiters.
    """

    scheme: str
    userinfo: str
    host: str
    port: str
    path: str
    query: str
    fragment: str
    query_present: bool = False
    fragment_present: bool = False
    authority_present: bool = False


def deconstruct_url(url: str) -> URL:
    """Transform the url into URL structure.

    Params:
        url : string : the URL

    Returns:
        URL

    """
    scheme, auth, path, query, fragment = _split_url(url)
    before_fragment, fragment_separator, _ = url.partition("#")
    auth = auth.rstrip()
    if scheme == "file" and WINDOWS_DRIVE_LETTER.fullmatch(auth):
        # A drive in the file host position belongs to the path.
        auth, path = "", f"/{auth}{path}"
    userinfo, separator, host_port = auth.rpartition("@")
    userinfo += separator
    if host_port.startswith("["):
        host, _, port = host_port.partition("]")
        host += "]"
        port = port.removeprefix(":")
    else:
        host, _, port = host_port.partition(":")
    return URL(
        fragment=fragment,
        host=host,
        path=path,
        port=port or "",
        query=query,
        scheme=scheme,
        userinfo=userinfo or "",
        query_present="?" in before_fragment,
        fragment_present=bool(fragment_separator),
        authority_present=url.startswith("//", len(scheme) + 1 if scheme else 0),
    )


def reconstruct_url(url: URL) -> str:
    """Reconstruct string url from URL.

    Params:
        url : URL object instance

    Returns:
        string : reconstructed url string

    """
    auth = (url.userinfo or "") + url.host
    if url.port:
        auth += ":" + url.port
    if url.authority_present and not auth:
        scheme_prefix = f"{url.scheme}:" if url.scheme else ""
        result = f"{scheme_prefix}//{url.path}"
    else:
        result = urlunsplit((url.scheme, auth, url.path, "", ""))
    if url.query or url.query_present:
        result += "?" + url.query
    if url.fragment or url.fragment_present:
        result += "#" + url.fragment
    return result
