"""Integrations tests."""

from __future__ import annotations

import pytest

from url_normalize import url_humanize, url_normalize


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    "host",
    [
        "example\x1bc.com",
        "example\x85.com",
        "[fe80::1%eth0\x1b[2J\x1b[Hspoofed]",
        "[fe80::1%eth0\u202espoofed]",
        "[fe80::1%eth0\u2028spoofed]",
        "[fe80::1%eth0\u2029spoofed]",
    ],
)
def test_public_api_rejects_host_display_controls(transform, host):
    """Reject literal host controls without including them in the diagnostic."""
    with pytest.raises(ValueError, match=r"^Host must not contain display controls$"):
        transform(f"https://{host}/")


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://EXAMPLE.org\x00", "https://example.org/"),
        ("https://example.org:443\x00 \x1b", "https://example.org/"),
        ("//[::1]\x00", "https://[::1]/"),
        ("example.org:443\x00", "https://example.org/"),
        ("localhost:8080\x1b", "https://localhost:8080/"),
        ("https://example.org/a\x00", "https://example.org/a%00"),
        ("https://example.org/?q=x\x00", "https://example.org/?q=x%00"),
        ("https://example.org/#end\x00", "https://example.org/#end%00"),
        ("https://example.org%00", "https://example.org%00/"),
        ("mailto:user@example.org\x00", "mailto:user@example.org%00"),
    ],
)
def test_trailing_control_padding_only_at_end_of_authority(transform, value, expected):
    """Clean outer padding without deleting component data or encoded bytes."""
    assert transform(value) == expected
    assert transform(expected) == expected


@pytest.mark.parametrize("suffix", ["/path", "?", "#"])
def test_control_before_a_component_delimiter_is_internal(suffix):
    """Even an empty query or fragment ends the authority before the input ends."""
    with pytest.raises(UnicodeError, match="Host must not contain display controls"):
        url_normalize(f"https://example.org\x00{suffix}")
    with pytest.raises(ValueError, match="Port must contain only ASCII digits"):
        url_normalize(f"https://example.org:443\x00{suffix}")


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    "value",
    [
        "https://:443/example.net/x",
        "https://:8443/example.net/x",
        "http://@/a",
        "http://:80/",
        "http://:80?q=1",
        "http:// :80/a",
        "https:// ./example.net/x",
        "ftp://:21/a",
        "ftps://user:password@/a",
        "ws://:80/example.net/x",
        "wss://:443/example.net/x",
        "ws://@/example.net/x",
        "wss://:8443/example.net/x",
        "//:443/a",
        "///",
    ],
)
def test_public_api_rejects_missing_host(transform, value):
    """A path must never become the host after dropping a port or userinfo."""
    with pytest.raises(ValueError, match=r"^Invalid URL authority$"):
        transform(value)


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize("domain", [":443", "\t", "\r\n", "/", "\\"])
def test_public_api_rejects_missing_default_domain_host(transform, domain):
    """A missing default host must not promote the first path segment."""
    with pytest.raises(ValueError, match=r"^Invalid URL authority$"):
        transform("/example.net/x", default_domain=domain)


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize("scheme", ["http", "https", "ftp", "ws", "wss"])
def test_backslash_ends_authority_before_domain_filtering(transform, scheme):
    """Use the browser's host even when the path looks like credentials."""
    # Adapted from the WHATWG URL tests for a backslash before an @ sign.
    # https://github.com/web-platform-tests/wpt/commit/07dce46b2e
    value = rf"{scheme}://one.example\@two.example/?left=1&right=2"
    rules = {"one.example": "left", "two.example": "right"}
    expected = f"{scheme}://one.example/@two.example/?left=1"
    assert transform(value, param_allowlist=rules) == expected
    assert transform(expected, param_allowlist=rules) == expected
    escaped = value.replace("\\", "%5C")
    assert transform(escaped, param_allowlist=rules) == (
        f"{scheme}://one.example%5C@two.example/?right=2"
    )


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    ("value", "options", "expected"),
    [
        (r"HTTPS:\\Example.org:443\Dir", {}, "https://example.org/Dir"),
        (
            r"http:/\example.org\dir",
            {"default_scheme": "unix"},
            "http://example.org/dir",
        ),
        (r"example.org:443\Dir", {}, "https://example.org/Dir"),
        (r"localhost:8000\Dir", {}, "https://localhost:8000/Dir"),
        (r"\\example.org\chat", {"default_scheme": " WSS: "}, "wss://example.org/chat"),
        (
            r"/\other.example\x",
            {"default_domain": "base.example"},
            "https://other.example/x",
        ),
        (
            r"\img\logo",
            {"default_domain": "base.example"},
            "https://base.example/img/logo",
        ),
        (
            "/x",
            {"default_domain": r"one.example\@two.example"},
            "https://one.example/@two.example/x",
        ),
        (r"..\images\logo.png", {}, "../images/logo.png"),
        (r"file:///C:\Dir\File", {}, "file:///C:/Dir/File"),
        (r"file:/\D:\Dir\File", {}, "file:///D:/Dir/File"),
        (r"\\d:\Dir\File", {"default_scheme": "file"}, "file:///d:/Dir/File"),
        (r"file:\\C|\Dir\File", {}, "file:///C:/Dir/File"),
        (r"file:\\server\share\doc", {}, "file://server/share/doc"),
        (
            r"ftps://one.example\@two.example/a\b",
            {},
            "ftps://one.example%5C@two.example/a%5Cb",
        ),
        (r"unix:///tmp/a\b", {}, "unix:///tmp/a%5Cb"),
        (r"mailto:a\b", {}, "mailto:a%5Cb"),
        (
            r"//example.org/a\b",
            {"default_scheme": "custom"},
            "custom://example.org/a%5Cb",
        ),
    ],
)
def test_backslash_repair_uses_effective_scheme(transform, value, options, expected):
    """Repair separators before classifying references or adding a domain."""
    assert transform(value, **options) == expected
    assert transform(expected, **options) == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_file_drive_is_distinct_from_a_single_letter_server(transform):
    """Move a drive into the path before selecting host-specific query rules."""
    rules = {"c": "server"}
    suffix = "?local=0&server=1#part"
    local = "file:///C:/Dir/File#part"
    server = "file://c/Dir/File?server=1#part"
    assert transform(r"file://C:\Dir\File" + suffix, param_allowlist=rules) == local
    assert transform("file://c/Dir/File" + suffix, param_allowlist=rules) == server
    assert transform(local, param_allowlist=rules) == local
    assert transform(server, param_allowlist=rules) == server


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_public_api_rejects_default_domain_display_controls(transform):
    """Apply host display protection to an injected authority too."""
    with pytest.raises(ValueError, match=r"^Host must not contain display controls$"):
        transform("/path", default_domain="example\x1bc.com")


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_public_api_preserves_readable_ipv6_zone_text(transform):
    """Retain ordinary RTL text and join controls in case-sensitive zones."""
    value = "https://[fe80::1%EthA-שלום-می\u200cروم]/"
    assert transform(value) == value


@pytest.mark.parametrize(
    ("suffix", "normalized_suffix"),
    [
        ("/a&", "/a&"),
        ("/a ", "/a%20"),
        ("/a\ufeff", "/a%EF%BB%BF"),
        ("/?q=why?", "/?q=why?"),
        ("/?q=x ", "/?q=x%20"),
        ("/?q=x\ufeff", "/?q=x%EF%BB%BF"),
        ("/#part&", "/#part&"),
        ("/#part?", "/#part?"),
        ("/#part ", "/#part%20"),
    ],
)
def test_public_api_preserves_trailing_component_data(suffix, normalized_suffix):
    """Preserve trailing punctuation and whitespace belonging to components."""
    assert url_normalize(f"https://example.com{suffix}") == (
        f"https://example.com{normalized_suffix}"
    )


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_public_api_rejects_removed_charset_argument(transform):
    """Reject the removed option instead of silently ignoring an encoding request."""
    with pytest.raises(TypeError, match="unexpected keyword argument 'charset'"):
        transform("https://example.com/é", charset="iso-8859-1")


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    "value", ["example.com/path", "https://example.com/path", "../path"]
)
def test_public_api_rejects_invalid_default_scheme_even_when_unused(transform, value):
    """Report a configuration error consistently for any nonempty URL."""
    with pytest.raises(ValueError, match=r"^default_scheme must be a scheme name"):
        transform(value, default_scheme="https://")


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    ("value", "options", "expected"),
    [
        ("///example.com/a", {}, "https://example.com/a"),
        ("///example.com/a", {"default_domain": "\t"}, "https://example.com/a"),
        ("/a", {"default_domain": "example.com\r\n"}, "https://example.com/a"),
        ("https:///example.com/a", {}, "https://example.com/a"),
        ("ws:example.com/chat", {}, "ws://example.com/chat"),
        ("wss:///example.com/chat", {}, "wss://example.com/chat"),
        (
            "///EXAMPLE.com:443/chat?ref=1&id=2",
            {"default_scheme": "WSS:", "param_denylist": {"example.com": "ref"}},
            "wss://example.com/chat?id=2",
        ),
        (
            "////EXAMPLE.com:80/a//b?ref=1&id=2",
            {
                "default_scheme": "HTTP:",
                "collapse_slashes": False,
                "param_denylist": {"example.com": "ref"},
            },
            "http://example.com/a//b?id=2",
        ),
        ("///tmp/doc", {"default_scheme": "file"}, "file:///tmp/doc"),
        ("///tmp/app.sock", {"default_scheme": "unix"}, "unix:///tmp/app.sock"),
        (
            "/path?flag=#",
            {
                "default_scheme": " HTTP: ",
                "default_domain": "example.com:80",
                "keep_empty_components": True,
            },
            "http://example.com/path?flag=#",
        ),
        (
            "example.com/path",
            {"default_scheme": "git+ssh.v1:"},
            "git+ssh.v1://example.com/path",
        ),
    ],
)
def test_public_api_accepts_normalized_default_scheme(
    transform, value, options, expected
):
    """Use the normalized default with injected authorities and custom schemes."""
    result = transform(value, **options)
    assert result == expected
    assert transform(result, **options) == result


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize("value", ["", None])
def test_public_api_empty_input_skips_default_scheme_validation(transform, value):
    """Preserve the existing empty-input pass-through without consulting options."""
    assert transform(value, default_scheme="https://") == value


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (
            "HTTP://User:PaSS@Example.COM:080/socket?b=2&a=1#end",
            "http://User:PaSS@example.com/socket?b=2&a=1#end",
        ),
        ("HTTPS://Example.COM:0443/socket", "https://example.com/socket"),
        ("WS://Example.COM:080/socket", "ws://example.com/socket"),
        ("WSS://[2001:DB8::1]:0443/socket", "wss://[2001:db8::1]/socket"),
        ("http://example.com:443/socket", "http://example.com:443/socket"),
        ("https://example.com:80/socket", "https://example.com:80/socket"),
        ("ws://example.com:443/socket", "ws://example.com:443/socket"),
        ("wss://example.com:80/socket", "wss://example.com:80/socket"),
        ("https://example.com:065536/", "https://example.com:65536/"),
    ],
)
def test_public_api_normalizes_scheme_specific_ports(transform, value, expected):
    """Normalize ports without changing credentials or unrelated components."""
    assert transform(value) == expected
    assert transform(expected) == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    "value",
    [
        "http://example.com:abc/",
        "https://user:p[ass@example.org:abc/",
        r"https://user:pa\ss@example.org/",
        "http://EXAMPLE.COM:\uff18\uff10/",
        "http://[::1]:²/",
        "https://User:PaSS@EXAMPLE.COM:٠٤٤٣/path?b=2&a=1#end",
        "//example.com:%38%30/path",
        "custom://example.com:-1/path",
    ],
)
def test_public_api_rejects_invalid_port_syntax(transform, value):
    """Reject malformed ports in explicit and inferred URL authorities."""
    with pytest.raises(ValueError, match=r"^Port must contain only ASCII digits$"):
        transform(value)


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_public_api_rejects_invalid_default_domain_port(transform):
    """Apply the same port syntax check to an injected default authority."""
    with pytest.raises(ValueError, match=r"^Port must contain only ASCII digits$"):
        transform("/path", default_domain="example.com:abc")


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    "value", ["mailto:user:abc@example.com", "./example.com:abc/path"]
)
def test_public_api_preserves_colons_outside_authorities(transform, value):
    """Keep opaque payloads and explicit relative paths outside port validation."""
    assert transform(value) == value
    assert transform(transform(value)) == value


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_public_api_normalizes_long_padded_port(transform):
    """Remove a heavily padded default port while retaining Unicode and policies."""
    value = "http://[::1]:" + "0" * 5000 + "80/%C3%A9?#"
    path = "é" if transform is url_humanize else "%C3%A9"
    expected = f"http://[::1]/{path}?#"
    assert transform(value, keep_empty_components=True) == expected
    assert transform(expected, keep_empty_components=True) == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        # Inspired by w3lib 2.5.0 TestCanonicalizeUrl.test_normalize_ipv6_host:
        # https://github.com/scrapy/w3lib/blob/v2.5.0/tests/test_url.py
        (
            "http://User:PaSS@[2001:0DB8:0:0:0:0:0:1]:0081/path?b=2&a=1#end",
            "http://User:PaSS@[2001:db8::1]:81/path?b=2&a=1#end",
        ),
        ("wss://[2001:0DB8:0:0:0:0:0:1]:0443/socket", "wss://[2001:db8::1]/socket"),
        (
            "custom://[2001:db8::1:1:1:1:1]/path",
            "custom://[2001:db8:0:1:1:1:1:1]/path",
        ),
        (
            "https://[::FFFF:C000:280]:8443/path",
            "https://[::ffff:192.0.2.128]:8443/path",
        ),
    ],
)
def test_public_api_canonicalizes_ipv6_literals(transform, value, expected):
    """Normalize equivalent IP spellings without changing other URL components."""
    assert transform(value) == expected
    assert transform(expected) == expected
    assert url_normalize(url_humanize(value)) == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_public_api_compresses_ipv6_with_zone_and_preservation_options(transform):
    """Keep the zone identifier, Unicode and selected path/component policies."""
    value = "https://[FE80:0:0:0:0:0:0:ABCD%25EthA]:443/a//%C3%A9?#"
    options = {"collapse_slashes": False, "keep_empty_components": True}
    path = "é" if transform is url_humanize else "%C3%A9"
    expected = f"https://[fe80::abcd%25EthA]/a//{path}?#"
    assert transform(value, **options) == expected
    assert transform(expected, **options) == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_public_api_compresses_ipv6_default_domain(transform):
    """Apply the same address spelling to an injected default authority."""
    assert (
        transform("/path", default_domain="[2001:0DB8:0:0:0:0:0:1]:443")
        == "https://[2001:db8::1]/path"
    )


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("WS://Example.COM", "ws://example.com/"),
        ("WSS://Example.COM", "wss://example.com/"),
        ("ws://example.com:080?b=2&a=1", "ws://example.com/?b=2&a=1"),
        ("wss://example.com:443?b=2&a=1", "wss://example.com/?b=2&a=1"),
        ("ws://[2001:DB8::1]:443", "ws://[2001:db8::1]:443/"),
        ("wss://example.com:80", "wss://example.com:80/"),
    ],
)
def test_public_api_normalizes_empty_websocket_paths(transform, value, expected):
    """Use a root path while preserving WebSocket query order and non-default ports."""
    assert transform(value) == expected
    assert transform(expected) == expected


@pytest.mark.parametrize(
    "value",
    [
        "-",
        "",
        "/..foo",
        "/.foo",
        "/foo..",
        "/foo.",
        "ftp://user:pass@ftp.foo.net/foo/bar",
        "http://127.0.0.1/",
        "http://example.com:8080/",
        "http://example.com/?a&b",
        "http://example.com/?q=%5C",
        "http://example.com/?q=%C3%87",
        "http://example.com/?q=%E2%85%A0",
        "http://example.com/",
        "http://example.com/~jane",
        "http://example.com/a/b",
        "http://example.com/FOO",
        "http://user:password@example.com/",
        "http://www.foo.com:8000/foo",
        # from rfc2396bis
        "ftp://ftp.is.co.za/rfc/rfc1808.txt",
        "http://www.ietf.org/rfc/rfc2396.txt",
        "ldap://[2001:db8::7]/c=GB?objectClass?one",
        "mailto:John.Doe@example.com",
        "news:comp.infosystems.www.servers.unix",
        "tel:+1-816-555-1212",
        "telnet://192.0.2.16:80/",
        "urn:oasis:names:specification:docbook:dtd:xml:4.1.2",
        # Issue #36: Fragment with '=' should not be encoded
        "https://docs.google.com/spreadsheets/d/abcd/edit#gid=1234",
    ],
)
def test_url_normalize_no_changes_expected(value: str) -> None:
    """Assert url_normalize do not change URI if not required.

    http://www.intertwingly.net/wiki/pie/PaceCanonicalIds
    """
    assert url_normalize(value) == value


@pytest.mark.parametrize("separator", [".", "\u3002", "\uff0e", "\uff61"])
def test_url_normalize_trailing_idna_separator_is_idempotent(separator):
    """Canonicalize equivalent trailing host dots in one normalization pass."""
    value = f"https://Example.COM{separator}:443/path?q=1#section"
    normalized = url_normalize(value)
    assert normalized == "https://example.com/path?q=1#section"
    assert url_normalize(normalized) == normalized


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_domain_filters_and_display_use_the_same_host(transform):
    """Only whitespace after the final dot is authority padding."""
    path = "/report?token=demo&keep=2"
    deny = {"example.org": "token"}
    with pytest.raises(ValueError, match=r"^Invalid URL authority$"):
        transform("///example.org ." + path, param_denylist=deny)

    url = "///example.org. " + path
    expected = "https://example.org/report?keep=2"
    assert transform(url, param_denylist=deny) == expected
    assert transform(url, param_allowlist={"example.org": "keep"}) == expected
    assert transform(url, param_denylist="token") == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://.example.com/", "https://.example.com/"),
        ("https://a..example.com/", "https://a..example.com/"),
        ("https://example.com../", "https://example.com../"),
        ("https://example.com\u3002./", "https://example.com../"),
        ("https://./", "https://./"),
        ("https://../", "https://../"),
        ("https://159.189.213../", "https://159.189.213../"),
        (".example.com/page", "https://.example.com/page"),
        ("a..example.com/path", "https://a..example.com/path"),
        ("//a..example.com/path", "https://a..example.com/path"),
        ("custom://a..example.com/path", "custom://a..example.com/path"),
        (
            "https://User:PaSS@a..EXAMPLE.COM:8443/path?q=1#end",
            "https://User:PaSS@a..example.com:8443/path?q=1#end",
        ),
    ],
)
def test_public_api_preserves_empty_host_labels(transform, value, expected):
    """Preserve unusual host boundaries through both public entry points."""
    assert transform(value) == expected
    assert transform(expected) == expected
    assert url_normalize(url_humanize(value)) == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_public_api_preserves_empty_labels_in_default_domain(transform):
    """Apply host policy to an explicitly supplied default domain too."""
    assert (
        transform("/path", default_domain="a..example.com")
        == "https://a..example.com/path"
    )


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    ("raw", "canonical"),
    [
        ("example.\u200b.org", "example..org"),
        ("example.%C2%AD.org", "example..org"),
        ("a.\u00ad._service.org", "a.._service.org"),
        ("a.%C2%AD._service.org", "a.._service.org"),
        ("A" * 64 + ".org", "a" * 64 + ".org"),
        ("%41" * 64 + ".org", "a" * 64 + ".org"),
        ("XN--" + "9" * 64 + ".org", "xn--" + "9" * 64 + ".org"),
        ("xn%2D%2D" + "9" * 64 + ".org", "xn--" + "9" * 64 + ".org"),
    ],
)
def test_recovered_host_matches_only_its_own_domain_rules(transform, raw, canonical):
    """Use the same host for default domains, filters, display and a second pass."""
    path = "/doc?keep=1&drop=2"
    expected = f"https://{canonical}/doc?keep=1"
    rules = {"example.org": "drop", canonical: "keep"}
    assert transform(f"https://{raw}{path}", param_allowlist=rules) == expected
    assert transform(path, default_domain=raw, param_allowlist=rules) == expected
    assert (
        transform(f"https://{canonical}{path}", param_denylist={raw: "drop"})
        == expected
    )
    assert transform(expected, param_allowlist={raw: "keep"}) == expected


def test_long_international_label_round_trips():
    """Keep a validated Punycode label even when its ASCII form exceeds 63 bytes."""
    # UTS #46 IdnaTestV2 boundary case. The resulting A-label is 64 bytes.
    unicode_label = "1234567890ä1234567890123456789012345678901234567890123456"
    ascii_label = "xn--12345678901234567890123456789012345678901234567890123456-fxe"
    display = f"https://{unicode_label}.org/doc"
    normalized = f"https://{ascii_label}.org/doc"
    assert url_normalize(display) == normalized
    assert url_normalize(normalized) == normalized
    assert url_humanize(normalized) == display
    assert url_humanize(display) == display


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize(
    "host", ["exam\uff3bple.org", "bü\uff3dcher.org", "\uff3b::1\uff3d"]
)
def test_mapped_brackets_cannot_create_host_syntax(transform, host):
    """Reject brackets introduced by IDNA without exposing the authority."""
    with pytest.raises(ValueError, match=r"^Invalid URL authority$"):
        transform(f"https://user:secret@{host}/doc")
    with pytest.raises(ValueError, match=r"^Invalid URL authority$"):
        transform("/doc", default_domain=host)


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
@pytest.mark.parametrize("scheme", ["https", "ws", "wss", "file"])
@pytest.mark.parametrize("host", ["\u200b", "%C2%AD"])
def test_ignored_only_hostname_cannot_disappear(transform, scheme, host):
    """An explicit host cannot disappear into a local file or a path segment."""
    with pytest.raises(ValueError, match=r"^Invalid URL authority$"):
        transform(f"{scheme}://{host}/example.net/doc")


def test_host_label_preservation_allows_unicode_humanization():
    """Decode safe Unicode without merging labels or dropping empty delimiters."""
    value = "https://.BÜCHER..de../%C3%A9?#"
    normalized = "https://.xn--bcher-kva..de../%C3%A9?#"
    displayed = "https://.bücher..de../é?#"

    assert url_normalize(value, keep_empty_components=True) == normalized
    assert url_humanize(value, keep_empty_components=True) == displayed
    assert url_normalize(displayed, keep_empty_components=True) == normalized


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("/../foo", "/foo"),
        ("/./../foo", "/foo"),
        ("/./foo", "/foo"),
        ("/./foo/.", "/foo/"),
        ("//www.foo.com/", "https://www.foo.com/"),
        ("/foo/../bar", "/bar"),
        ("/foo/./bar", "/foo/bar"),
        ("/foo//", "/foo/"),
        ("/foo///bar//", "/foo/bar/"),
        ("/foo/bar/..", "/foo/"),
        ("/foo/bar/../..", "/"),
        ("/foo/bar/../../../../baz", "/baz"),
        ("/foo/bar/../../../baz", "/baz"),
        ("/foo/bar/../../", "/"),
        ("/foo/bar/../../baz", "/baz"),
        ("/foo/bar/../", "/foo/"),
        ("/foo/bar/../baz", "/foo/baz"),
        ("/foo/bar/.", "/foo/bar/"),
        ("/foo/bar/./", "/foo/bar/"),
        ("http://:@example.com/", "http://example.com/"),
        ("http://@example.com/", "http://example.com/"),
        ("http://127.0.0.1:80/", "http://127.0.0.1/"),
        ("http://example.com:081/", "http://example.com:81/"),
        ("http://example.com:80/", "http://example.com/"),
        ("http://example.com", "http://example.com/"),
        ("http://example.com/?b&a", "http://example.com/?b&a"),
        ("http://example.com/?q=%5c", "http://example.com/?q=%5C"),
        ("http://example.com/?q=%C7", "http://example.com/?q=%C7"),
        ("http://example.com/?q=C%CC%A7", "http://example.com/?q=%C3%87"),
        ("http://EXAMPLE.COM/", "http://example.com/"),
        ("http://example.com/%7Ejane", "http://example.com/~jane"),
        ("http://example.com/a/../a/b", "http://example.com/a/b"),
        ("http://example.com/a/./b", "http://example.com/a/b"),
        (
            "http://example.com/#!5753509/hello-world",
            "http://example.com/#!5753509/hello-world",
        ),
        (
            "http://USER:pass@www.Example.COM/foo/bar",
            "http://USER:pass@www.example.com/foo/bar",
        ),
        ("http://www.example.com./", "http://www.example.com/"),
        ("http://www.foo.com:80/foo", "http://www.foo.com/foo"),
        ("http://www.foo.com.:81/foo", "http://www.foo.com:81/foo"),
        ("http://www.foo.com./foo/bar.html", "http://www.foo.com/foo/bar.html"),
        ("http://www.foo.com/%7Ebar", "http://www.foo.com/~bar"),
        ("http://www.foo.com/%7ebar", "http://www.foo.com/~bar"),
        (
            "пример.испытание/Служебная:Search/Test",
            "https://xn--e1afmkfd.xn--80akhbyknj4f/%D0%A1%D0%BB%D1%83%D0%B6%D0%B5%D0%B1%D0%BD%D0%B0%D1%8F:Search/Test",
        ),
        # Issue #19: http:example.com
        ("http:example.com", "http://example.com/"),
        ("http:example.com/path", "http://example.com/path"),
        ("ftp:test.com/files", "ftp://test.com/files"),
        ("https:www.example.com", "https://www.example.com/"),
    ],
)
def test_url_normalize_expected_changes(value: str, expected: str) -> None:
    """Assert url_normalize return expected results."""
    assert url_normalize(value) == expected


def test_url_normalize_filtered() -> None:
    """Assert url_normalize return expected results."""
    url = "/?a&b"
    expected = "/"

    actual = url_normalize(url, filter_params=True)

    assert actual == expected


def test_url_normalize_with_http_scheme() -> None:
    """Assert we could use http scheme as default."""
    url = "//www.foo.com/"
    expected = "http://www.foo.com/"

    actual = url_normalize(url, default_scheme="http")

    assert actual == expected


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("/foo.png", "https://example.com/foo.png"),
        ("//google.com", "https://google.com/"),
        ("//example.com:80/foo.png", "https://example.com:80/foo.png"),
        ("//example.com/foo.png?foo=bar", "https://example.com/foo.png?foo=bar"),
        ("http://google.com", "http://google.com/"),
    ],
)
def test_url_normalize_with_default_domain(url: str, expected: str) -> None:
    """Assert we could use default_domain parameter."""
    actual = url_normalize(url, default_domain="example.com")

    assert actual == expected


def test_url_normalize_with_default_domain_and_scheme() -> None:
    """Assert we can use both default_domain and default_scheme together."""
    url = "/foo.png"
    expected = "http://example.com/foo.png"

    actual = url_normalize(url, default_scheme="http", default_domain="example.com")

    assert actual == expected


@pytest.mark.parametrize("component", ["/{value}", "/?q={value}", "/#{value}"])
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("%ff", "%FF"),
        ("%C7", "%C7"),
        ("%E0%A4%A", "%E0%A4%25A"),
        ("%FFe%CC%81", "%FF%C3%A9"),
        ("e%CC%81", "%C3%A9"),
        ("%EF%BF%BD", "%EF%BF%BD"),
    ],
)
def test_url_normalize_preserves_invalid_utf8_octets(component, value, expected):
    """Preserve invalid octets while normalizing valid Unicode to NFC."""
    prefix = "https://example.com"
    normalized = prefix + component.format(value=expected)
    assert url_normalize(prefix + component.format(value=value)) == normalized
    assert url_normalize(normalized) == normalized


@pytest.mark.parametrize("prefix", [" ", "\t", "\r\n", "\u00a0"])
@pytest.mark.parametrize("default_domain", [None, "default.example"])
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("http://example.com/path ", "http://example.com/path%20"),
        ("//x:443/path ", "https://x/path%20"),
        ("example.com/?q=x ", "https://example.com/?q=x%20"),
        ("/path ", "/path%20"),
        ("", ""),
        ("-", "-"),
    ],
)
def test_url_normalize_strips_leading_whitespace_before_defaults(
    prefix, default_domain, value, expected
):
    """Ignore leading whitespace before default-domain and scheme selection."""
    if default_domain and value.startswith("/") and not value.startswith("//"):
        expected = f"https://{default_domain}{expected}"
    actual = url_normalize(prefix + value, default_domain=default_domain)
    assert actual == expected
    assert url_normalize(actual, default_domain=default_domain) == expected


@pytest.mark.parametrize("api", [url_normalize, url_humanize])
@pytest.mark.parametrize("prefix", ["../a//b", "custom://example.com/a//b"])
def test_reserved_query_escapes_compose_with_url_policies(api, prefix):
    """Keep query escaping independent of scheme and path/empty-component policy."""
    value = f"{prefix}?q=a%2fb&q=c%3bd&flag=&flag#"
    expected = f"{prefix}?q=a%2Fb&q=c%3Bd&flag=&flag#"
    assert api(value, collapse_slashes=False, keep_empty_components=True) == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_escaped_zone_preserves_spelling(transform):
    """Validate the IPv6 address while retaining the complete zone and port."""
    url = "https://u@[FE80:0:0::1%25Eth%2d%30]:080/path?x#f"
    assert transform(url) == "https://u@[fe80::1%25Eth%2d%30]:80/path?x#f"


@pytest.mark.parametrize("host", ["[ab::c::d%25Eth%2D0]", "[fe80::1%25Eth%xx]"])
def test_invalid_scoped_authority(host):
    """Keep validation for invalid addresses and malformed extra escapes."""
    with pytest.raises(ValueError, match="Invalid URL authority"):
        url_normalize(f"https://{host}/")


@pytest.mark.parametrize("host", ["ΟΣ.gr", "ΟΣ\u3002gr", "ΟΣ\uff0egr", "ΟΣ\uff61gr"])
def test_sigma_host_with_equivalent_separators(host):
    """Use IDNA case mapping for every supported label separator."""
    assert url_normalize(f"https://{host}/") == "https://xn--0xai.gr/"


@pytest.mark.parametrize(
    ("encoded", "canonical"),
    [
        ("%65xample.com", "example.com"),
        ("b%C3%BCcher.de", "xn--bcher-kva.de"),
        ("example%2Ecom", "example.com"),
        ("my%5Fservice.example", "my_service.example"),
        ("b%C3%BCcher._service.example", "xn--bcher-kva._service.example"),
    ],
)
def test_escaped_host_matches_domain_rules(encoded, canonical):
    """Use the same host spelling in URLs and in domain rules."""
    expected = f"https://{canonical}/?page=2"
    assert (
        url_normalize(f"https://{encoded}/?page=2", param_allowlist={canonical: "page"})
        == expected
    )
    assert url_normalize(expected, param_allowlist={encoded: "page"}) == expected
    assert url_normalize(url_humanize(expected)) == expected


@pytest.mark.parametrize(
    ("host", "canonical"),
    [
        ("\uff0565xample.com", "example.com"),
        ("%\uff16\uff15xample.com", "example.com"),
        ("example%\u00ad2ecom", "example.com"),
        ("ex%\u200c61mple.com", "example.com"),
        ("ré%7\u200c3umé.fr", "xn--rsum-bpad.fr"),
        ("b\uff05C3\uff05BCcher.de", "xn--bcher-kva.de"),
        ("faß.\uff0565xample.de", "xn--fa-hia.example.de"),
        ("one.example\uff3cDir", "one.example%5cdir"),
        ("one.example\ufe68Dir", "one.example%5cdir"),
    ],
)
def test_mapped_host_escapes_reach_canonical_domain(host, canonical):
    """Use one hostname for normalization, display, and domain-specific rules."""
    url = f"https://{host}/?page=2&ref=1"
    normalized = f"https://{canonical}/?page=2&ref=1"
    filtered = f"https://{canonical}/?page=2"
    assert url_normalize(url) == normalized
    assert url_normalize(normalized) == normalized
    assert url_normalize(url_humanize(url)) == normalized
    assert url_normalize(url, param_denylist={host: "ref"}) == filtered
    assert url_normalize(url, param_allowlist={canonical: "page"}) == filtered
    assert url_normalize(normalized, param_allowlist={host: "page"}) == filtered


@pytest.mark.parametrize(
    ("host", "canonical"),
    [
        ("exa\uff052Fmple.com", "exa%2fmple.com"),
        ("\uff052565xample.com", "%2565xample.com"),
        ("\uff05FF.example", "%ff.example"),
        ("ré\uff052Fumé.fr", "xn--r%2fum-bvaf.fr"),
    ],
)
def test_mapped_host_escapes_preserve_opaque_spelling(host, canonical):
    """Keep reserved, double-encoded and invalid escapes stable after mapping."""
    normalized = f"https://{canonical}/"
    assert url_normalize(f"https://{host}/") == normalized
    assert url_normalize(normalized) == normalized


@pytest.mark.parametrize(
    "host", ["exa%2fmple.com", "%ff.example", "%2565xample.com", "%e2%80%ae.example"]
)
def test_host_escapes_retain_unsupported_bytes(host):
    """Keep reserved and malformed host escapes out of structural syntax."""
    url = f"https://{host}/"
    assert url_normalize(url) == url


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_domain_rule_strips_exactly_one_www(transform):
    """Require the same domain comparison for raw and canonical lookup keys."""
    url = "https://www.www.example.com/?a=1&b=2"
    rules = {"www.example.com": "a", "www.www.EXAMPLE.com:443": "b"}
    assert transform(url, param_allowlist=rules) == url.replace("a=1&", "")
    assert transform(url, param_denylist=rules) == url.replace("&b=2", "")


@pytest.mark.parametrize("scheme", ["demo.scheme", "localhost"])
@pytest.mark.parametrize(
    ("raw", "escaped"), [("%32", "%32"), ("2%33", "%323"), ("%32%33", "%323")]
)
def test_numeric_opaque_path_retains_scheme(scheme, raw, escaped):
    """Keep a numeric first segment from being reclassified as a hostname port."""
    url = f"{scheme}:{raw}/home?#"
    expected = f"{scheme}:{escaped}/home?#"
    options = {"keep_empty_components": True}
    assert url_normalize(url, **options) == expected
    assert url_normalize(expected, **options) == expected
    assert url_humanize(url, **options) == expected


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_leading_bom_preserves_destination_and_domain_filter(transform):
    """Recognize the scheme even when a file starts with a byte order mark."""
    value = "\ufeffhttps://example.org/x?id=1&ref=mail"
    assert transform(value, param_allowlist={"example.org": "id"}) == (
        "https://example.org/x?id=1"
    )


@pytest.mark.parametrize("transform", [url_normalize, url_humanize])
def test_blank_inputs_skip_scheme_validation(transform):
    """Treat inputs emptied by cleanup like the empty string."""
    assert transform(" \t", default_scheme="https::") == ""
    assert transform(" \ufeff\t", default_scheme="https::") == ""
