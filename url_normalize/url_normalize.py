"""URL normalize main module.

Copyright (c) 2020 Nikolay Panov
This module is part of url-normalize package and is released under the MIT License:
https://opensource.org/licenses/MIT

"""

from __future__ import annotations

from typing import overload

from ._schemes import AUTHORITY_SCHEMES
from ._url import URL, cleanup_url_input, deconstruct_url, reconstruct_url
from .normalize_fragment import normalize_fragment
from .normalize_host import normalize_host
from .normalize_path import normalize_path
from .normalize_port import normalize_port
from .normalize_query import normalize_query_fields, resolve_query_rules
from .normalize_scheme import DEFAULT_SCHEME, normalize_scheme
from .normalize_userinfo import normalize_userinfo
from .param_filter import _ParamRules  # noqa: TC001 - resolve runtime annotations
from .provide_url_scheme import resolve_url


@overload
def url_normalize(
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
def url_normalize(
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


def url_normalize(  # noqa: PLR0913
    url: str | None,
    *,  # Force keyword-only arguments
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
    """URI normalization routine.

    Sometimes you get an URL by a user that just isn't a real
    URL because it contains unsafe characters like ' ' and so on.
    This function can fix some of the problems in a similar way
    browsers handle data entered by the user:

    >>> url_normalize('http://de.wikipedia.org/wiki/Elf (Begriffsklärung)')
    'http://de.wikipedia.org/wiki/Elf%20(Begriffskl%C3%A4rung)'

    Explicit relative references keep their relative form. Document-relative paths
    resolve internal dots, retain unresolved parents, and honor the slash options.

    Params:
        url : str | None : URL to normalize
        default_scheme : str : scheme for bare hosts and network-path references;
            accepts surrounding whitespace and an optional trailing colon
        default_domain : str | None : optional
            Default domain to use for absolute paths (starting with '/')
        strip_credentials : bool : optional
            Remove the username and password from the authority (False by default).
            This leaves secrets in other components untouched.
        filter_params : bool : optional
            Enable built-in allowlist filtering when no custom rule is supplied
            (False by default)
        param_allowlist : optional
            Override with one name, a sequence or set of names, or a domain map whose
            values are single names, sequences or sets. Any value other than None
            enables filtering, including an empty collection, regardless of
            filter_params.
        param_denylist : optional
            Remove one name, a sequence or set of names, or names from a domain map.
            Applied without filter_params; denied names override allowed names.
            An empty collection removes nothing.
        remove_tracking_params : bool : optional
            Remove the built-in set of exact, case-sensitive tracker names
            in addition to custom filtering (False by default). Does not enable
            the built-in domain allowlist; removal overrides allowed names.
        sort_query : bool : optional
            Sort by normalized, percent-encoded query key after filtering,
            retaining equal-key order and value separators (False by default).
        collapse_slashes : bool : optional
            Collapse literal path slashes after resolving dot segments
            (True by default); set False to preserve repeated slashes
        remove_trailing_slash : bool : optional
            Remove trailing literal slashes after dot resolution and optional
            collapsing, keeping the root slash (False by default)
        keep_empty_components : bool : optional
            Preserve query and fragment delimiters when their content is empty,
            including a query emptied by parameter filtering (False by default)
        strip_fragment : bool : optional
            Remove the entire fragment and its delimiter (False by default),
            overriding keep_empty_components for the fragment only
        strip_text_fragment : bool : optional
            Remove text highlights while keeping anchors and other fragment
            directives (False by default). strip_fragment takes precedence.

    Returns:
        str | None : a normalized url

    Raises:
        TypeError: If the cleaned URL is nonempty and default_scheme is not a string.
        ValueError: If the cleaned URL is nonempty and default_scheme has invalid
            syntax, even if the URL already has a scheme. URL parsing can also raise
            ValueError for malformed input.

    """
    return _normalize_url(
        url,
        raise_on_error=True,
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


def _parse_url(url: str, *, strip_credentials: bool) -> URL:
    """Normalize the host before choosing domain-specific filters."""
    parts = deconstruct_url(url)
    host = normalize_host(parts.host)
    # A path must never become the host. Display must also see the same
    # host as the filters, even after a final dot or port disappears.
    trimmed_host = host.rstrip()
    if (parts.scheme in AUTHORITY_SCHEMES and not trimmed_host) or (
        host != trimmed_host and not normalize_port(parts.port, parts.scheme)
    ):
        msg = "Invalid URL authority"
        raise ValueError(msg)
    return parts._replace(
        scheme=normalize_scheme(parts.scheme),
        host=host,
        userinfo="" if strip_credentials else normalize_userinfo(parts.userinfo),
    )


def _normalize_url(  # noqa: PLR0913
    url: str | None,
    *,
    raise_on_error: bool,
    default_scheme: str,
    default_domain: str | None,
    strip_credentials: bool,
    filter_params: bool,
    param_allowlist: _ParamRules | None,
    param_denylist: _ParamRules | None,
    remove_tracking_params: bool,
    sort_query: bool,
    collapse_slashes: bool,
    remove_trailing_slash: bool,
    keep_empty_components: bool,
    strip_fragment: bool,
    strip_text_fragment: bool,
) -> str | None:
    """Share normalization while limiting error recovery to URL data."""
    if url is not None:
        url = cleanup_url_input(url)
    if not url:
        return url
    url, used_default_domain = resolve_url(url, default_scheme, default_domain)
    try:
        parts = _parse_url(url, strip_credentials=strip_credentials)
    except ValueError:
        if raise_on_error or used_default_domain:
            raise
        return None

    # Rule lookup and encoding may raise errors unrelated to the input URL.
    rules = None
    if parts.query:
        rules = resolve_query_rules(
            parts.host,
            filter_params=filter_params,
            param_allowlist=param_allowlist,
            param_denylist=param_denylist,
            remove_tracking_params=remove_tracking_params,
        )
    # Check an applied port setting outside recovery for malformed URL data.
    port = normalize_port(parts.port, parts.scheme) if used_default_domain else None
    try:
        query = (
            normalize_query_fields(parts.query, *rules, sort_query=sort_query)
            if rules is not None
            else ""
        )
        fragment = (
            ""
            if strip_fragment
            else normalize_fragment(
                parts.fragment, strip_text_fragment=strip_text_fragment
            )
        )
        if port is None:
            port = normalize_port(parts.port, parts.scheme)
        path = normalize_path(
            parts.path,
            parts.scheme,
            collapse_slashes=collapse_slashes,
            remove_trailing_slash=remove_trailing_slash,
        )
    except ValueError:
        if raise_on_error:
            raise
        return None
    return reconstruct_url(
        parts._replace(
            port=port,
            query=query,
            query_present=keep_empty_components and parts.query_present,
            fragment=fragment,
            fragment_present=(
                not strip_fragment and keep_empty_components and parts.fragment_present
            ),
            path=path,
        )
    )


def try_normalize(  # noqa: PLR0913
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
    """Return the normalized URL or None if normalization rejects the input.

    Accept the same options as url_normalize(). Preserve successful results,
    including the empty string. None input returns None. Errors in the default
    scheme, an applied default domain or query rules still raise.
    """
    return _normalize_url(
        url,
        raise_on_error=False,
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
