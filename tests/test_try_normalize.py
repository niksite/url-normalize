"""Check the non-raising result for malformed URLs through the package export."""

from inspect import signature

import pytest

from url_normalize import try_normalize, url_normalize


def test_try_normalize_has_the_same_parameters():
    """Keep keyword names, defaults and annotations in sync."""
    assert signature(try_normalize).parameters == signature(url_normalize).parameters


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (None, None),
        ("", ""),
        ("\ufeff \n", ""),
        ("HTTP://Example.com:80/a/../b", "http://example.com/b"),
        ("bücher.de/résumé", "https://xn--bcher-kva.de/r%C3%A9sum%C3%A9"),
        (r"https://one.example\@two.example/", "https://one.example/@two.example/"),
        ("https://user:p[ass@example.org/", "https://user:p%5Bass@example.org/"),
        ("../img/icon.png", "../img/icon.png"),
        ("example.org:65536/", "https://example.org:65536/"),
    ],
)
def test_try_normalize_preserves_successful_results(url, expected):
    """Use the same repairs and normalization rules without adding validation."""
    assert try_normalize(url=url) == url_normalize(url) == expected


@pytest.mark.parametrize(
    ("url", "error"),
    [
        ("https://user:secret@[bad]/", ValueError),
        ("https://:443/example.net/x", ValueError),
        ("https://example.org:abc/", ValueError),
        ("https://e\u202e.org/", UnicodeError),
        ("https://exam\uff3bple.org/", UnicodeError),
        ("https://\u200b/", UnicodeError),
        ("https://a.\u200c.org/", UnicodeError),
        ("https://\ud800@example.org/", UnicodeEncodeError),
        ("https://example.org/\ud800", UnicodeEncodeError),
        ("https://example.org/?q=\ud800", UnicodeEncodeError),
        ("https://example.org/#\ud800", UnicodeEncodeError),
        ("https://example.org:bad/?q=\ud800", UnicodeEncodeError),
    ],
)
def test_try_normalize_returns_none_for_malformed_urls(url, error):
    """Only the optional-returning API converts rejected URLs to None."""
    with pytest.raises(error):
        url_normalize(url)
    assert try_normalize(url) is None


def test_try_normalize_applies_options_before_deciding_the_result():
    """Pass options through to normalization, including those that remove data."""
    assert try_normalize("#section", strip_fragment=True) == ""
    assert try_normalize("example.org/#\ud800", strip_fragment=True) == (
        "https://example.org/"
    )
    assert try_normalize("google.com/?q=test&drop=2", filter_params=True) == (
        "https://google.com/?q=test"
    )
    assert (
        try_normalize(
            "/a//b/?z=3&drop=4&y=2&utm_source=ad&x=1#",
            default_scheme=" HTTP: ",
            default_domain="EXAMPLE.org:80",
            param_allowlist={"example.org": ["z", "x", "y", "utm_source"]},
            param_denylist="y",
            remove_tracking_params=True,
            sort_query=True,
            collapse_slashes=False,
            remove_trailing_slash=True,
            keep_empty_components=True,
        )
        == "http://example.org/a//b?x=1&z=3#"
    )


def test_try_normalize_does_not_hide_caller_errors():
    """Keep bad options and incorrect input types visible to callers."""
    with pytest.raises(ValueError, match="default_scheme"):
        try_normalize("https://example.org:abc/", default_scheme="https://")
    with pytest.raises(TypeError, match="default_scheme"):
        try_normalize("example.org", default_scheme=None)
    with pytest.raises(TypeError):
        try_normalize(123)
    with pytest.raises(TypeError, match="unexpected keyword argument"):
        try_normalize("example.org", unknown=True)
    assert try_normalize(" \n", default_scheme="https://") == ""


def test_try_normalize_keeps_query_rule_errors_visible():
    """Distinguish a broken rule source from a malformed query in the URL."""

    class Rules(dict):
        """Represent a broken caller-supplied mapping."""

        def __contains__(self, key) -> bool:
            """Fail while looking up rules for the current hostname."""
            msg = "Rule lookup failed"
            raise ValueError(msg)

    with pytest.raises(ValueError, match="Rule lookup failed"):
        try_normalize("example.org/?id=42", param_allowlist=Rules())
    with pytest.raises(UnicodeError):
        try_normalize("example.org/?id=42", param_denylist=["\ud800"])
    assert try_normalize("example.org/?id=\ud800", param_allowlist="id") is None
    assert try_normalize("example.org/?id=\ud800", param_denylist="id") == (
        "https://example.org/"
    )


@pytest.mark.parametrize("path", ["/docs", r"\docs"])
@pytest.mark.parametrize("domain", ["example.org:bad", "[bad]", "\t", "bad\u202e.org"])
def test_try_normalize_distinguishes_the_default_domain_from_url_data(path, domain):
    """Report an invalid configured authority only when the path uses it."""
    with pytest.raises(ValueError, match=r"authority|Port|controls"):
        try_normalize(path, default_domain=domain)
    assert (
        try_normalize("//example.org/", default_domain=domain) == "https://example.org/"
    )
    assert try_normalize("//[bad]/", default_domain=domain) is None
    assert try_normalize("/\ud800", default_domain="example.org") is None
