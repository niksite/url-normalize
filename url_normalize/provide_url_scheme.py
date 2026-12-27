"""URL scheme validation and attachment."""

from __future__ import annotations

import re

from ._schemes import AUTHORITY_SCHEMES, SPECIAL_SCHEMES, looks_like_host_port
from ._url import C0_AND_SPACE, cleanup_url_input
from .normalize_scheme import DEFAULT_SCHEME
from .provide_url_domain import provide_url_domain


def _repair_backslashes(url: str, scheme: str) -> str:
    """Treat backslashes as separators only in special URL authorities and paths."""
    if "\\" not in url or scheme not in SPECIAL_SCHEMES:
        return url
    delimiter = re.search(r"[?#]", url)
    end = delimiter.start() if delimiter else len(url)
    return url[:end].replace("\\", "/") + url[end:]


def provide_url_scheme(
    url: str, default_scheme: str = DEFAULT_SCHEME, default_domain: str | None = None
) -> str:
    """Attach a scheme to host inputs, preserving explicit relative references.

    Params:
        url : string : the URL
        default_scheme : string : default scheme, with an optional trailing colon
            and surrounding whitespace, e.g. 'https' or 'HTTPS:'
        default_domain : optional domain for paths starting with a single slash

    Returns:
        string : updated url with validated/attached scheme

    Raises:
        TypeError: If default_scheme is not a string.
        ValueError: If default_scheme is not a valid scheme name.

    """
    return resolve_url(cleanup_url_input(url), default_scheme, default_domain)[0]


def resolve_url(
    url: str, default_scheme: str, default_domain: str | None
) -> tuple[str, bool]:
    """Resolve cleaned input and report whether default_domain supplied the host."""
    if not isinstance(default_scheme, str):
        msg = "default_scheme must be a string"
        raise TypeError(msg)
    default_scheme = default_scheme.strip().removesuffix(":")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9+.-]*", default_scheme):
        msg = "default_scheme must be a scheme name such as 'https' or 'https:'"
        raise ValueError(msg)
    default_scheme = default_scheme.lower()

    if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", url):
        scheme_part, rest = url.split(":", 1)
        scheme = scheme_part.lower()
        if not looks_like_host_port(scheme, rest.rstrip(C0_AND_SPACE), default_scheme):
            rest = _repair_backslashes(rest, scheme)
            if scheme in AUTHORITY_SCHEMES:
                rest = "//" + rest.lstrip("/")
            return f"{scheme_part}:{rest}", False

    # A mixed slash pair can introduce a host, bypassing the default domain.
    url = _repair_backslashes(url, default_scheme)
    if default_domain:
        default_domain = _repair_backslashes(default_domain, default_scheme)

    # Repair only the original input. A blank default domain must leave the
    # host empty so the first path segment cannot become the destination.
    if url.startswith("///") and default_scheme in AUTHORITY_SCHEMES:
        url = "//" + url.lstrip("/")
    expanded = provide_url_domain(url, default_domain)
    if expanded.startswith("//"):
        return f"{default_scheme}:{expanded}", expanded != url
    is_relative_reference = re.match(r"\.{1,2}(?:/|[?#]|$)|[?#]", url)
    if not url or url == "-" or url.startswith("/") or is_relative_reference:
        return url, False
    return f"{default_scheme}://{url}", False
