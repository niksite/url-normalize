"""Check the non-raising result for malformed URLs through the package export."""

from inspect import signature

import pytest

from url_normalize import try_humanize, try_normalize, url_humanize, url_normalize


@pytest.mark.parametrize("transform", [try_normalize, url_humanize, try_humanize])
def test_public_functions_have_the_same_parameters(transform):
    """Keep keyword names, defaults and annotations in sync."""
    assert signature(transform).parameters == signature(url_normalize).parameters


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
        ("https://example.org :8443/", "https://example.org :8443/"),
    ],
)
def test_try_functions_preserve_successful_results(url, expected):
    """Use the same repairs and normalization rules without adding validation."""
    assert try_normalize(url=url) == url_normalize(url) == expected
    assert try_humanize(url=url) == url_humanize(url)


@pytest.mark.parametrize(
    ("url", "error"),
    [
        ("https://user:secret@[bad]/", ValueError),
        ("https://:443/example.net/x", ValueError),
        ("https://example.org:abc/", ValueError),
        ("///example.org ./report", ValueError),
        ("https://alice:p[ass@example.org ./report", ValueError),
        ("wss:///example.org \u200b/report", ValueError),
        ("///example.org :0443/report", ValueError),
        ("https://alice:p[ass@example.org :/report", ValueError),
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
@pytest.mark.parametrize(
    ("strict", "attempt"),
    [(url_normalize, try_normalize), (url_humanize, try_humanize)],
)
def test_try_functions_return_none_for_malformed_urls(url, error, strict, attempt):
    """Only the optional-returning functions convert rejected URLs to None."""
    with pytest.raises(error):
        strict(url)
    assert attempt(url) is None


@pytest.mark.parametrize("transform", [try_normalize, try_humanize])
def test_try_functions_apply_options_before_deciding_the_result(transform):
    """Pass options through to normalization, including those that remove data."""
    assert transform("#section", strip_fragment=True) == ""
    assert (
        transform("example.org/#\ud800", strip_fragment=True) == "https://example.org/"
    )
    assert transform("google.com/?q=test&drop=2", filter_params=True) == (
        "https://google.com/?q=test"
    )
    assert (
        transform(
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


@pytest.mark.parametrize("transform", [try_normalize, try_humanize])
def test_try_functions_do_not_hide_caller_errors(transform):
    """Keep bad options and incorrect input types visible to callers."""
    with pytest.raises(ValueError, match="default_scheme"):
        transform("https://example.org:abc/", default_scheme="https://")
    with pytest.raises(TypeError, match="default_scheme"):
        transform("example.org", default_scheme=None)
    with pytest.raises(TypeError):
        transform(123)
    with pytest.raises(TypeError, match="unexpected keyword argument"):
        transform("example.org", unknown=True)
    assert transform(" \n", default_scheme="https://") == ""


@pytest.mark.parametrize("transform", [try_normalize, try_humanize])
def test_try_functions_keep_query_rule_errors_visible(transform):
    """Distinguish a broken rule source from a malformed query in the URL."""

    class Rules(dict):
        """Represent a broken caller-supplied mapping."""

        def __contains__(self, key) -> bool:
            """Fail while looking up rules for the current hostname."""
            msg = "Rule lookup failed"
            raise ValueError(msg)

    with pytest.raises(ValueError, match="Rule lookup failed"):
        transform("example.org/?id=42", param_allowlist=Rules())
    url = "https://alice:p[ass@example.org ./report?token=demo"
    assert transform(url, strip_credentials=True, param_denylist=Rules()) is None
    assert transform("///example.org :443/?id=42", param_allowlist=Rules()) is None
    with pytest.raises(UnicodeError):
        transform("example.org/?id=42", param_denylist=["\ud800"])
    assert transform("example.org/?id=\ud800", param_allowlist="id") is None
    assert transform("example.org/?id=\ud800", param_denylist="id") == (
        "https://example.org/"
    )


@pytest.mark.parametrize("transform", [try_normalize, try_humanize])
@pytest.mark.parametrize("path", ["/docs", r"\docs"])
@pytest.mark.parametrize(
    "domain", ["example.org:bad", "example.org .", "[bad]", "\t", "bad\u202e.org"]
)
def test_try_functions_distinguish_the_default_domain_from_url_data(
    transform, path, domain
):
    """Report an invalid configured authority only when the path uses it."""
    with pytest.raises(ValueError, match=r"authority|Port|controls"):
        transform(path, default_domain=domain)
    assert transform("//example.org/", default_domain=domain) == "https://example.org/"
    assert transform("//[bad]/", default_domain=domain) is None
    assert transform("/\ud800", default_domain="example.org") is None


@pytest.mark.parametrize("transform", [try_normalize, try_humanize])
@pytest.mark.parametrize("path", ["/?\ud800=x", "/?id=\ud800", "/#\ud800"])
def test_try_functions_report_a_bad_configured_port_even_on_malformed_input(
    transform, path
):
    """An applied port setting must stay visible when URL data is invalid."""
    with pytest.raises(ValueError, match="Port"):
        transform(path, default_domain="example.org:bad")
    assert transform(path, default_domain="example.org") is None
