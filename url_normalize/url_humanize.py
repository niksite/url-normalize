"""URL humanization."""

from __future__ import annotations

import re
import unicodedata
from functools import partial
from typing import TYPE_CHECKING, overload
from urllib.parse import unquote

import idna

from ._encoding import RESERVED_ESCAPE_PATTERN, has_display_controls
from ._url import deconstruct_url, reconstruct_url
from .normalize_fragment import FRAGMENT_ASCII_ESCAPE_RE
from .normalize_scheme import DEFAULT_SCHEME
from .param_filter import _ParamRules  # noqa: TC001 - resolve runtime annotations
from .url_normalize import try_normalize, url_normalize

if TYPE_CHECKING:
    from typing import TypedDict

    class _DisplayChanges(TypedDict, total=False):
        """Text components eligible for humanization, excluding presence flags."""

        host: str
        userinfo: str
        path: str
        query: str
        fragment: str


UNICODE_REPLACEMENT_CHARACTER = "\ufffd"
# Browsers can send different requests for a bare % and %25.
_DISPLAY_ESCAPES = f"%25|{RESERVED_ESCAPE_PATTERN}"
_USERINFO_ESCAPE_RE = re.compile(f"({_DISPLAY_ESCAPES})")
# Some URL parsers leave ^ and | literal in paths. With a file: base, /D|/
# can also switch drives even when the displayed path round-trips here.
_PATH_ESCAPES = f"{_DISPLAY_ESCAPES}|%5E|%7C"
_PATH_ESCAPE_RE = re.compile(f"({_PATH_ESCAPES})")
# Browsers can also send literal backticks and braces in queries.
# Decode each key and value independently, even if a neighbor contains invalid UTF-8.
_QUERY_BOUNDARY_RE = re.compile(f"([&=]|{_PATH_ESCAPES}|%60|%7B|%7D)")


def _humanize_host(host: str) -> str:
    return ".".join(_humanize_host_label(label) for label in host.split("."))


def _humanize_host_label(label: str) -> str:
    try:
        return idna.decode(label)
    except idna.IDNAError:
        return label


def _safe_unquote(value: str) -> str:
    if "%" not in value:
        return value
    decoded = unquote(value)
    if (
        UNICODE_REPLACEMENT_CHARACTER in decoded
        or "\\" in decoded
        or has_display_controls(decoded)
    ):
        return value
    return decoded


def _humanize_text(value: str, preserve: re.Pattern[str]) -> str:
    """Decode text between escapes that must stay intact in this component."""
    if "%" not in value:
        return value
    return "".join(
        part if index % 2 else _safe_unquote(part)
        for index, part in enumerate(preserve.split(value))
    )


def _humanize_userinfo(value: str) -> str:
    """Keep characters that normalize to authority delimiters escaped."""
    readable = _humanize_text(value, _USERINFO_ESCAPE_RE)
    if not readable.isascii():
        data = readable.removesuffix("@").replace(":", "")
        folded = unicodedata.normalize("NFKC", data)
        if any(char in folded for char in "/\\?#@:[]"):
            return value
    return readable


@overload
def url_humanize(
    url: str,
    *,
    default_scheme: str = DEFAULT_SCHEME,
    default_domain: str | None = None,
    strip_credentials: bool = False,
    filter_params: bool = False,
    param_allowlist: _ParamRules | None = None,
    param_denylist: _ParamRules | None = None,
    remove_tracking_params: bool = False,
    sort_query: bool = False,
    collapse_slashes: bool = True,
    remove_trailing_slash: bool = False,
    keep_empty_components: bool = False,
    strip_fragment: bool = False,
    strip_text_fragment: bool = False,
) -> str: ...


@overload
def url_humanize(
    url: None,
    *,
    default_scheme: str = DEFAULT_SCHEME,
    default_domain: str | None = None,
    strip_credentials: bool = False,
    filter_params: bool = False,
    param_allowlist: _ParamRules | None = None,
    param_denylist: _ParamRules | None = None,
    remove_tracking_params: bool = False,
    sort_query: bool = False,
    collapse_slashes: bool = True,
    remove_trailing_slash: bool = False,
    keep_empty_components: bool = False,
    strip_fragment: bool = False,
    strip_text_fragment: bool = False,
) -> None: ...


def url_humanize(  # noqa: PLR0913
    url: str | None,
    *,
    default_scheme: str = DEFAULT_SCHEME,
    default_domain: str | None = None,
    strip_credentials: bool = False,
    filter_params: bool = False,
    param_allowlist: _ParamRules | None = None,
    param_denylist: _ParamRules | None = None,
    remove_tracking_params: bool = False,
    sort_query: bool = False,
    collapse_slashes: bool = True,
    remove_trailing_slash: bool = False,
    keep_empty_components: bool = False,
    strip_fragment: bool = False,
    strip_text_fragment: bool = False,
) -> str | None:
    """Return a human-readable URL representation when it is safe.

    The input is normalized first. Humanization then decodes display-friendly
    components only when the result normalizes back to that same URL, so decoding
    is intentionally conservative around reserved URL characters and malformed
    percent-encoded bytes. Bidirectional controls and Unicode line/paragraph
    separators remain escaped for display; literal host display controls raise
    UnicodeError (a ValueError subclass). Userinfo, paths and queries keep
    escaped percent signs and reserved characters encoded. Paths and queries
    also keep pipes and carets escaped, and queries keep backticks and braces
    escaped. Spaces at the end of the URL stay encoded. Fragments retain all
    ASCII escapes to preserve embedded syntax.
    Empty query and fragment delimiters are dropped unless keep_empty_components is
    enabled. Path slashes collapse by default;
    set collapse_slashes=False to preserve repeated slashes. The selected path
    and empty-component policies are also used for round-trip checks.
    The default_scheme option uses the same cleanup and validation as
    url_normalize(). Validation runs when the cleaned URL is nonempty.
    Supplying param_allowlist enables filtering, even for an empty collection
    or when filter_params=False. Use filter_params=True without a custom rule
    to select the built-in domain rules.
    The param_denylist option accepts the same rule forms and removes matching
    names without filter_params; denied names override allowed names.
    Set remove_tracking_params=True to also remove the built-in set of exact,
    case-sensitive tracker names, including allowed ones. Disabled by default;
    it does not enable the built-in domain allowlist.
    Set sort_query=True to sort by normalized, percent-encoded keys after
    filtering, preserving equal-key order and value separators. Disabled by
    default; displayed names retain the same order as normalized names.
    Set strip_credentials=True to remove the username and password before display.
    Set strip_text_fragment=True to remove text highlights while keeping anchors
    and other fragment directives. Both options are disabled by default.
    Set strip_fragment=True to remove the entire fragment and its delimiter
    before display decoding. Disabled by default; overrides keep_empty_components
    for the fragment only.
    """
    normalized = url_normalize(
        url,
        default_scheme=default_scheme,
        default_domain=default_domain,
        strip_credentials=strip_credentials,
        filter_params=filter_params,
        param_allowlist=param_allowlist,
        param_denylist=param_denylist,
        remove_tracking_params=remove_tracking_params,
        sort_query=sort_query,
        collapse_slashes=collapse_slashes,
        remove_trailing_slash=remove_trailing_slash,
        keep_empty_components=keep_empty_components,
        strip_fragment=strip_fragment,
        strip_text_fragment=strip_text_fragment,
    )
    return _humanize_normalized(
        normalized,
        sort_query=sort_query,
        collapse_slashes=collapse_slashes,
        remove_trailing_slash=remove_trailing_slash,
        keep_empty_components=keep_empty_components,
    )


def try_humanize(  # noqa: PLR0913
    url: str | None,
    *,
    default_scheme: str = DEFAULT_SCHEME,
    default_domain: str | None = None,
    strip_credentials: bool = False,
    filter_params: bool = False,
    param_allowlist: _ParamRules | None = None,
    param_denylist: _ParamRules | None = None,
    remove_tracking_params: bool = False,
    sort_query: bool = False,
    collapse_slashes: bool = True,
    remove_trailing_slash: bool = False,
    keep_empty_components: bool = False,
    strip_fragment: bool = False,
    strip_text_fragment: bool = False,
) -> str | None:
    """Humanize a URL, returning None if its syntax or Unicode is invalid.

    Accept the same options as url_humanize() and preserve successful results,
    including the empty string. None input returns None. Errors in the default
    scheme, an applied default domain or query rules still raise.
    """
    normalized = try_normalize(
        url,
        default_scheme=default_scheme,
        default_domain=default_domain,
        strip_credentials=strip_credentials,
        filter_params=filter_params,
        param_allowlist=param_allowlist,
        param_denylist=param_denylist,
        remove_tracking_params=remove_tracking_params,
        sort_query=sort_query,
        collapse_slashes=collapse_slashes,
        remove_trailing_slash=remove_trailing_slash,
        keep_empty_components=keep_empty_components,
        strip_fragment=strip_fragment,
        strip_text_fragment=strip_text_fragment,
    )
    return _humanize_normalized(
        normalized,
        sort_query=sort_query,
        collapse_slashes=collapse_slashes,
        remove_trailing_slash=remove_trailing_slash,
        keep_empty_components=keep_empty_components,
    )


def _humanize_normalized(
    normalized: str | None,
    *,
    sort_query: bool,
    collapse_slashes: bool,
    remove_trailing_slash: bool,
    keep_empty_components: bool,
) -> str | None:
    """Check display candidates against the original normalization result."""
    if not normalized:
        return normalized

    normalize_candidate = partial(
        try_normalize,
        sort_query=sort_query,
        collapse_slashes=collapse_slashes,
        remove_trailing_slash=remove_trailing_slash,
        keep_empty_components=keep_empty_components,
    )
    parts = deconstruct_url(normalized)
    readable: _DisplayChanges = {
        "host": _humanize_host(parts.host),
        "userinfo": _humanize_userinfo(parts.userinfo),
        "path": _humanize_text(parts.path, _PATH_ESCAPE_RE),
        "fragment": _humanize_text(parts.fragment, FRAGMENT_ASCII_ESCAPE_RE),
        "query": _humanize_text(parts.query, _QUERY_BOUNDARY_RE),
    }
    for component, value in readable.items():
        if value == getattr(parts, component):
            continue
        change: _DisplayChanges = {component: value}
        candidate = parts._replace(**change)
        if normalize_candidate(reconstruct_url(candidate)) == normalized:
            parts = candidate
    # Browsers trim literal spaces from the end of the URL before resolving dots.
    display = reconstruct_url(parts)
    trimmed = display.rstrip(" ")
    return trimmed + "%20" * (len(display) - len(trimmed))
