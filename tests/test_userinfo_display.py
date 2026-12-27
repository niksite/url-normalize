"""Keep credential data distinct from URL separators in readable output."""

from urllib.parse import unquote, urlsplit

import pytest

from url_normalize import try_humanize, try_normalize, url_humanize, url_normalize


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://user@example.com", "https://example.com/"),
        ("https://:pass@example.com", "https://example.com/"),
        ("//u%40x:p@ss@EXAMPLE.com:8443/a", "https://example.com:8443/a"),
        ("ftp://user:p%40ss@[2001:DB8::1]/docs", "ftp://[2001:db8::1]/docs"),
        ("ssh://git@example.com/project", "ssh://example.com/project"),
        ("mailto:user@example.com", "mailto:user@example.com"),
        (r"https://one.example\@two.example/", "https://one.example/@two.example/"),
        (
            "https://user:p[ass@example.com/@me?token=demo#@section",
            "https://example.com/@me?token=demo#@section",
        ),
    ],
)
def test_strip_credentials_only_removes_parsed_userinfo(value, expected):
    """Keep the destination and non-credential data, including other @ signs."""
    for transform in (url_normalize, try_normalize, url_humanize, try_humanize):
        assert transform(value, strip_credentials=True) == expected
        assert transform(expected, strip_credentials=True) == expected


def test_strip_credentials_keeps_domain_filtering_and_host_checks():
    """Validate the host even when removing credentials from a default domain."""
    for transform in (url_normalize, try_normalize, url_humanize, try_humanize):
        assert (
            transform(
                "/report?keep=1&drop=2",
                default_domain="user:p%40ss@EXAMPLE.org:443",
                strip_credentials=True,
                param_allowlist={"example.org": "keep"},
            )
            == "https://example.org/report?keep=1"
        )
        with pytest.raises(ValueError, match="Invalid URL authority"):
            transform("/report", default_domain="user@[bad]", strip_credentials=True)

    invalid = "https://user:pass@/example.org/report"
    assert try_normalize(invalid, strip_credentials=True) is None
    assert try_humanize(invalid, strip_credentials=True) is None
    for transform in (url_normalize, url_humanize):
        with pytest.raises(ValueError, match="Invalid URL authority"):
            transform(invalid, strip_credentials=True)


@pytest.mark.parametrize(
    ("credentials", "encoded"),
    [
        ("user:p[ass", "user:p%5Bass"),
        ("user:p]ass", "user:p%5Dass"),
        ("user[team]", "user%5Bteam%5D"),
        ("user:p[ass@work", "user:p%5Bass%40work"),
        ("user\uff3bteam", "user%EF%BC%BBteam"),
        ("user:p[ass\uff3d", "user:p%5Bass%EF%BC%BD"),
        ("user\ufe47team", "user%EF%B9%87team"),
        ("user:p\ufe48ass", "user:p%EF%B9%88ass"),
        ("us\uff20er:p\uff1ass", "us%EF%BC%A0er:p%EF%BC%9Ass"),
        ("a\uff0fb\uff1fc\uff03d", "a%EF%BC%8Fb%EF%BC%9Fc%EF%BC%83d"),
        ("one.example\uff3c", "one.example%EF%BC%BC"),
        ("one.example\ufe68", "one.example%EF%B9%A8"),
        ("user:p\uff3css", "user:p%EF%BC%BCss"),
        ("user:p\ufe68ss", "user:p%EF%B9%A8ss"),
        ("user:\u2100", "user:%E2%84%80"),  # Expands to a/c under NFKC.
    ],
)
def test_raw_credentials_preserve_destination_and_display(credentials, encoded):
    """Keep brackets and delimiter lookalikes inside the credentials."""
    value = f"https://{credentials}@EXAMPLE.org:443/a?keep=1&drop=2"
    expected = f"https://{encoded}@example.org/a?keep=1"
    for transform in (url_normalize, url_humanize):
        result = transform(value, param_allowlist={"example.org": "keep"})
        assert result == expected
        assert transform(result) == result
        assert urlsplit(result).hostname == "example.org"


def test_raw_credentials_with_scoped_ipv6_default_domain():
    """Retain the original zone escapes while validating the actual address."""
    value = "u[p]@[FE80::1%25Eth%2d%30]:443"
    expected = "https://u%5Bp%5D@[fe80::1%25Eth%2d%30]/a"
    assert url_normalize("/a", default_domain=value) == expected
    assert url_humanize(expected) == expected


@pytest.mark.parametrize(
    "value",
    [
        "https://u[p]@[bad]/",
        "https://u[p]@/example.org",
        "https://u[p]@example.org\uff1a443/",
        "https://[bad]/user@example.org",
        "https://[bad]?user@example.org",
        "https://[bad]#user@example.org",
        "file://user:p[ass@host/path",
    ],
)
def test_credential_repair_keeps_invalid_authorities_rejected(value):
    """Only isolate credentials before the host in an eligible authority."""
    with pytest.raises(ValueError, match=r"^Invalid URL authority$"):
        url_normalize(value)


@pytest.mark.parametrize(
    ("credentials", "expected"),
    [
        ("alice%40example.net:secret", "alice%40example.net:secret"),
        ("user:p%40ss", "user:p%40ss"),
        ("alice%40example.net", "alice%40example.net"),
        ("us%C3%A9r%40example.net:p%C3%A4ss", "usér%40example.net:päss"),
        ("us%C3%A9r%3Aname:p%C3%A4ss", "usér%3Aname:päss"),
        ("us%C3%A9r:p%2F%C3%A4ss", "usér:p%2Fäss"),
        ("us%C3%A9r:p%3B%C3%A4ss", "usér:p%3Bäss"),
        ("us%C3%A9r%5B:p%5D%C3%A4ss", "usér%5B:p%5Däss"),
        ("us%C3%A9r%25:p50%25", "usér%25:p50%25"),
        ("user%2540name:pass", "user%2540name:pass"),
        ("user%40name:p%FFss", "user%40name:p%FFss"),
        ("User:PaSS", "User:PaSS"),
        ("us%C3%A9r:p%C3%A4ss", "usér:päss"),
    ],
)
def test_humanize_credentials_preserves_encoded_separators(credentials, expected):
    """Retain literal data escapes while showing safe Unicode and original case."""
    # normalize-url 10.0.0's stripAuthentication:false cases also retain %3A/%40:
    # https://github.com/sindresorhus/normalize-url/blob/v10.0.0/test.js
    value = f"https://{credentials}@example.com/resource"
    result = url_humanize(value)
    assert result == f"https://{expected}@example.com/resource"
    assert url_normalize(result) == url_normalize(value)
    assert url_humanize(result) == result
    original, displayed = urlsplit(value), urlsplit(result)
    assert displayed.netloc.count("@") == 1
    assert displayed.hostname == original.hostname
    assert unquote(displayed.username or "") == unquote(original.username or "")
    assert unquote(displayed.password or "") == unquote(original.password or "")


def test_humanize_credentials_preserves_other_components_and_options():
    """Protect only credential escapes while retaining selected URL policies."""
    value = "https://user%40name:p%40ss@example.com/a//b/?email=a%40b&drop=1#@anchor"
    result = url_humanize(
        value,
        collapse_slashes=False,
        remove_trailing_slash=True,
        param_denylist="drop",
    )
    assert result == ("https://user%40name:p%40ss@example.com/a//b?email=a%40b#@anchor")


def test_humanize_ftp_email_username():
    """Use the same credential boundary rule beyond HTTP URLs."""
    value = "ftp://user%40example.net:pass@example.com/file"
    assert url_humanize(value) == value
