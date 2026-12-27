# url-normalize

[![tests](https://github.com/niksite/url-normalize/actions/workflows/ci.yml/badge.svg)](https://github.com/niksite/url-normalize/actions/workflows/ci.yml)
[![Coveralls](https://img.shields.io/coveralls/github/niksite/url-normalize/master.svg)](https://coveralls.io/r/niksite/url-normalize)
[![PyPI](https://img.shields.io/pypi/v/url-normalize.svg)](https://pypi.org/project/url-normalize/)
[![Python Versions](https://img.shields.io/pypi/pyversions/url-normalize.svg)](https://pypi.org/project/url-normalize/)
[![License](https://img.shields.io/pypi/l/url-normalize.svg)](https://github.com/niksite/url-normalize/blob/master/LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

Normalize URLs for storage and comparison, remove tracking parameters or
make links easier to read. The Python library and CLI work offline without
fetching pages or following redirects.

- **Start here** · [Install](#installation) · [Quick start](#quick-start) ·
  [Python API](#python-api) · [CLI](#command-line-usage) ·
  [Options and CLI flags](#options-and-cli-flags) · [Upgrading](#upgrading)
- **Reference** · [Defaults](#normalization-behavior) ·
  [Queries](#query-parameters) ·
  [Credentials and fragments](#cleaning-links-for-sharing) ·
  [Paths](#paths-and-relative-urls) · [Hosts and ports](#hosts-and-ports)

## Installation

Requires **Python 3.11 or newer**. Install the library and CLI with pip.

```sh
python -m pip install url-normalize
```

From a source checkout, use `python -m pip install .` instead.
For the CLI alone, use [uv](https://docs.astral.sh/uv/).

```sh
uv tool install url-normalize
```

To run once without a permanent install, use `uvx url-normalize example.org`.

## Quick start

```python
from url_normalize import try_normalize, url_humanize, url_normalize

print(url_normalize("HTTP://Example.COM:80/a/../b"))
# Output: http://example.com/b

url = url_normalize("bücher.de/résumé")
print(url)
# Output: https://xn--bcher-kva.de/r%C3%A9sum%C3%A9

print(url_humanize(url))
# Output: https://bücher.de/résumé

print(try_normalize("https://example.org:bad/"))
# Output: None
```

From the terminal, remove known tracking parameters and keep the product ID.

```sh
url-normalize --remove-tracking-params "example.org/shop?id=7&utm_source=email"
# Output: https://example.org/shop?id=7
```

## Python API

Choose how to handle [malformed URLs][bad].

| Use case | Raise `ValueError` | Return `None` |
| --- | --- | --- |
| [Storage and comparison][norm] | `url_normalize()` | `try_normalize()` |
| [Display][display] | `url_humanize()` | `try_humanize()` |

[norm]: #normalization-behavior
[bad]: #handling-malformed-urls
[display]: #human-readable-urls

All four functions accept the same [options](#options-and-cli-flags) and return
`None` and `""` unchanged. For string input, `url_normalize()` and
`url_humanize()` return `str` on success. The two `try_` functions return
`str | None`.

### Handling malformed URLs

For string input, `try_normalize()` and `try_humanize()` return `None` when
normalization rejects the URL. A successful result can still contain an
[out-of-range port](#port-normalization).

Use `is not None` to keep successful empty strings, such as the result of
removing the fragment from `#intro`. To distinguish missing input from a
rejected URL, check for `None` before calling either function.

```python
from url_normalize import try_humanize

for value in ["https://example.org:bad/", "EXAMPLE.org/%C3%A9?utm_source=ad"]:
    result = try_humanize(value, remove_tracking_params=True)
    if result is not None:
        print(result)
# Output: https://example.org/é
```

To see why a URL failed, call `url_normalize()` or `url_humanize()` and
catch `ValueError`, which also covers `UnicodeError`.

All four functions raise for invalid settings or errors reading filter
rules. They check `default_scheme` whenever the input is nonempty after
[cleanup](#input-cleanup). They check the host and port in
[`default_domain`][scheme] only when the URL uses that domain.

### Human-readable URLs

`url_humanize()` and `try_humanize()` normalize the URL first, then decode
text that normalizes back to the same result. In paths and queries, letters
become readable while escaped separators, percent signs, pipes and carets
stay encoded. Queries also keep backticks and braces escaped.

```python
from url_normalize import url_humanize, url_normalize

normalized = "https://example.org/r%C3%A9sum%C3%A9/a%2Fb/50%25"
readable = url_humanize(normalized)
print(readable)
# Output: https://example.org/résumé/a%2Fb/50%25

assert url_normalize(readable) == normalized
```

Browsers can send different requests for `/50%` and `/50%25`. Normalization
encodes a bare percent sign, so both inputs display as `/50%25`.
Spaces at the end of a URL stay encoded as `%20` because browsers trim
literal trailing spaces. For example, `/a%20b%20` displays as `/a b%20`.

Credentials remain visible by default. Before sharing a link, consider
[removing credentials](#credential-removal) and checking its query for secrets.

## Command-line usage

Pass one quoted URL, or omit it to read one UTF-8 URL per line from a pipe
or redirected file. For live input, use LF or CRLF so the CLI can process
each line as it arrives. An explicit argument always wins. The CLI prints
a literal dash for `-` and a blank line for `""`.

Use `-H` (`--humanize`) for display, `-v` (`--version`) for the installed
version and `-h` (`--help`) for usage. The
[options table](#options-and-cli-flags) pairs CLI flags with Python keywords.

```sh
url-normalize -H "https://xn--bcher-kva.de/r%C3%A9sum%C3%A9"
# Output: https://bücher.de/résumé

url-normalize --param-allowlist page,id "example.org/?page=1&id=123&ref=test"
# Output: https://example.org/?page=1&id=123

printf '%s\n' 'example.org/a?utm_source=email' 'example.org/b' |
  url-normalize --remove-tracking-params
# Output: https://example.org/a
# Output: https://example.org/b
```

To process a file, redirect input and output.

```sh
url-normalize --strip-credentials --strip-text-fragment < urls.txt > clean.txt
```

The CLI prints one line per successful URL in input order, including
duplicates. A successful empty result prints a blank line. The CLI skips
blank input lines, including lines of whitespace or byte order marks.
Even on success, output line numbers can differ from input line numbers.

| Exit code | Meaning |
| --- | --- |
| `0` | All input URLs succeeded. |
| `1` | Invalid UTF-8 or a normalization error, including an invalid setting. |
| `2` | Argument syntax error or no URLs, including an empty or blank pipe. |

When a line fails, the CLI writes its number and the reason to standard
error, skips that URL and continues to the end. For example,
`-d example.org:bad` fails only on lines that use the default domain.
One failed line is enough for the batch to exit with `1`.

An unknown flag, a missing option value or omitting the URL at a terminal
causes a usage error (exit `2`).

## Options and CLI flags

Pass options by name in Python. The defaults are `default_scheme="https"`,
`collapse_slashes=True` and `None` for `default_domain`, `param_allowlist`
and `param_denylist`. All other switches default to `False`.

| Python keyword | CLI flag | What it does |
| --- | --- | --- |
| `default_scheme` | `-s`, `--default-scheme` | [Set the scheme][scheme] |
| `default_domain` | `-d`, `--default-domain` | [Add a host][scheme] |
| `collapse_slashes` | `--collapse-slashes`, `--no-collapse-slashes` | [Merge slashes][paths] |
| `remove_trailing_slash` | `--remove-trailing-slash` | [Trim slashes][paths] |
| `strip_credentials` | `--strip-credentials` | [Remove login details][creds] |
| `remove_tracking_params` | `--remove-tracking-params` | [Drop trackers][track] |
| `param_allowlist` | `-p`, `--param-allowlist` | [Keep named keys][filter] |
| `param_denylist` | `--param-denylist` | [Drop named keys][filter] |
| `filter_params` | `-f`, `--filter-params` | [Use domain rules][filter] |
| `sort_query` | `--sort-query` | [Sort by query key][sort] |
| `keep_empty_components` | `--keep-empty-components` | [Keep `?` and `#`][empty] |
| `strip_text_fragment` | `--strip-text-fragment` | [Drop highlights][frag] |
| `strip_fragment` | `--strip-fragment` | [Drop the whole fragment][frag] |

[scheme]: #default-domain-and-scheme
[paths]: #path-slashes-and-dot-segments
[creds]: #credential-removal
[track]: #tracking-parameter-removal
[filter]: #query-parameter-filtering
[sort]: #query-sorting
[empty]: #empty-query-and-fragment
[frag]: #fragment-removal

`--collapse-slashes` is on by default. Use `--no-collapse-slashes` or
`collapse_slashes=False` to preserve repeated slashes.

**Removing trackers?** Use `remove_tracking_params=True`. The built-in
allowlist (`filter_params=True`) drops **every** parameter on unlisted domains.

## Normalization behavior

The library and CLI use the same rules. By default, a bare host gets
`https://`, the scheme and host become lowercase, and the path loses
redundant slashes and dot segments. Query order and fragments are preserved.

| Input | Default result |
| --- | --- |
| `example.com` | `https://example.com/` |
| `site/page` | `https://site/page` |
| `./site/page` | `./site/page` |
| `HTTP://Example.COM:80/a/../b` | `http://example.com/b` |
| `https://example.com。/a//b///` | `https://example.com/a/b/` |
| `/a%2fb` | `/a%2Fb` |
| `?b=2&a=1&a=3` | `?b=2&a=1&a=3` |
| `?flag=&flag` | `?flag=&flag` |
| `https://example.com/?#` | `https://example.com/` |
| `../images/a.png` | `../images/a.png` |
| `#!/users/42` | `#!/users/42` |
| `#:~:text=hello%20world` | `#:~:text=hello%20world` |

International hostnames use IDNA, as in `bücher.de` → `xn--bcher-kva.de`.
Paths, query strings and fragments use NFC normalization and UTF-8
percent encoding for Unicode text.

Two URLs that normalize to the same string may serve different content.
Keep the original for signed URLs or whenever the exact bytes matter.

### Input cleanup

Leading whitespace, [C0 controls][padding] and byte order marks (`U+FEFF`)
are ignored. Tabs, carriage returns and newlines disappear anywhere in the
input. A byte order mark inside a path or query remains data.

The library trims whitespace at the end of the authority, even before
`/`, `?` or `#`. For example, `https://example.org /a` becomes
`https://example.org/a`.

When the URL ends at the host or port, trailing C0 controls are also
ignored. For example, `"https://example.org:443\x00"` becomes
`https://example.org/`. A NUL before `/`, `?` or `#` is still invalid there.

Trailing spaces and NULs in paths, queries and fragments remain data.
For example, `url_normalize("https://example.org/page ")` returns
`https://example.org/page%20`. Trim a pasted space first if it is padding.

### Empty query and fragment

Empty `?` and `#` delimiters disappear by default. Use
`keep_empty_components=True` to retain them, even if filtering removes
the last query parameter. Empty fields between `&` separators disappear
either way. An empty value (`flag=`) stays distinct from a bare key (`flag`).

```python
from url_normalize import url_normalize

print(url_normalize("example.org/?a&&b&"))
# Output: https://example.org/?a&b

print(url_normalize("example.org/?&&#", keep_empty_components=True))
# Output: https://example.org/?#
```

## Query parameters

### Query parameter filtering

By default, query parameters keep their original order and duplicates.

- **Remove known trackers** with [`remove_tracking_params=True`][track].
- **Drop specific names** with `param_denylist`. Other names pass through.
- **Keep only specific names** with `param_allowlist`. This enables
  filtering on its own and replaces any built-in allowlist.
- **Use the built-in domain rules** with `filter_params=True`.
  Only the four domains listed below have allowed keys.

```python
from url_normalize import url_normalize

url = "example.org/?page=2&id=123&ref=email"

print(url_normalize(url, param_allowlist=["id", "page"]))
# Output: https://example.org/?page=2&id=123

print(url_normalize(url, param_denylist="page"))
# Output: https://example.org/?id=123&ref=email

print(url_normalize(url, param_allowlist="id"))
# Output: https://example.org/?id=123
```

The [built-in rules][rules] keep `q` and `ie` on `google.com`, `q` on
`bing.com`, `wd` and `ie` on `baidu.com`, and `v` and `search_query` on
`youtube.com`. Denied names and tracker removals override allowed names.

```python
from url_normalize import url_normalize

url = "www.google.com/search?q=hello&ie=UTF-8&utm_source=email"
print(url_normalize(url, filter_params=True))
# Output: https://www.google.com/search?q=hello&ie=UTF-8

print(url_normalize(url, filter_params=True, param_denylist="ie"))
# Output: https://www.google.com/search?q=hello
```

#### Matching names and domains

**CLI.** Pass one comma-separated list per flag, such as `-p page,id` or
`--param-denylist page,id`. Spaces count, so `-p "page, id"` looks for a
space before `id`. Repeating either flag uses only its last list.
An empty string (`-p ""`) selects the empty name in `?=value`.

**Python.** `"page,id"` is one literal name. Use `["page", "id"]` for two.
Both filters accept a name, a reusable sequence or a set, including
tuples and frozensets. Convert one-shot iterators with `tuple(names)`.
Only Python accepts custom domain mappings, including read-only mappings.
Filters leave rules unchanged.

```python
from url_normalize import url_normalize

url = "example.org/?r%C3%A9sum%C3%A9=1&drop=2"
print(url_normalize(url, param_allowlist={"example.org": "résumé"}))
# Output: https://example.org/?r%C3%A9sum%C3%A9=1
```

- Names match normalized keys, including spaces and Unicode. Matching is
  case-sensitive and literal. `utm_*` has no wildcard meaning. `a/b` and
  `a%2Fb` match different keys.
- Domains match normalized hosts, ignoring the port and one leading `www.`.
  If both `example.org` and `www.example.org` have rules, the `example.org`
  rule wins for both hosts regardless of order. Other subdomains need
  their own rules.
- An empty collection or unmatched domain allows nothing in an allowlist
  and removes nothing in a denylist. To disable the allowlist, use
  `param_allowlist=None` and `filter_params=False`.

### Tracking parameter removal

`remove_tracking_params=True` removes known campaign and click identifiers
on any domain. It is off by default because removing them affects attribution.

```python
from url_normalize import url_normalize

url = "example.com/product?id=123&ttclid=abc&srsltid=xyz"
print(url_normalize(url))
# Output: https://example.com/product?id=123&ttclid=abc&srsltid=xyz

print(url_normalize(url, remove_tracking_params=True))
# Output: https://example.com/product?id=123

url = "example.com/search?ref=main&source=books&utm_source=email"
print(url_normalize(url, remove_tracking_params=True))
# Output: https://example.com/search?ref=main&source=books
```

The preset checks query keys only. It matches `%75tm_source` but keeps
`UTM_SOURCE`, `utm_custom`, `gclid_extra` and generic names such as `ref`,
`source`, `keyword` and `session_id`. It adds to any custom denylist.
To keep a name from the preset, leave the preset off and supply your own
`param_denylist`.

#### Tracking names by provider

- **UTM** ([Google Analytics][utm], [schema][schema], [Yandex][yandex])
  `utm_id`, `utm_source`, `utm_medium`, `utm_campaign`, `utm_source_platform`,
  `utm_term`, `utm_content`, `utm_creative_format`, `utm_marketing_tactic`,
  `utm_referrer`
- **Google** ([Analytics][analytics], [Ads][ads], [Merchant Center][merchant])
  `gclid`, `dclid`, `gbraid`, `wbraid`, `gad_source`, `gad_campaignid`, `srsltid`
- **Other click IDs**
  [`fbclid`][meta], [`msclkid`][microsoft], [`ttclid`][tiktok], [`twclid`][x]
- **[Yandex and Openstat][yandex]**
  `yclid`, `ymclid`, `ysclid`, `yzclid`, `yqrid`, `_openstat`
- **[Mailchimp][mailchimp]**
  `mc_cid`, `mc_eid`, `mc_tc`
- **Matomo and Piwik** ([campaigns][matomo], [defaults][piwik], [aliases][mtm])
  `mtm_campaign`, `mtm_keyword`, `mtm_source`, `mtm_medium`, `mtm_content`,
  `mtm_cid`, `mtm_group`, `mtm_placement`, `mtm_kwd`, `mtm_cpn`, `mtm_clid`,
  `matomo_campaign`, `pk_campaign`, `piwik_campaign`, `pk_kwd`, `piwik_kwd`,
  `pk_keyword`, `matomo_kwd`

### Query sorting

Use `sort_query=True` for cache or deduplication keys only when your
application treats the order of different keys as interchangeable.

```python
from url_normalize import url_normalize

url = "https://example.com/search?tag=red&page=2&tag=blue"
print(url_normalize(url))
# Output: https://example.com/search?tag=red&page=2&tag=blue

print(url_normalize(url, sort_query=True))
# Output: https://example.com/search?page=2&tag=red&tag=blue
```

Sorting happens after filtering. It compares normalized, percent-encoded
keys in ascending order. Empty keys sort first, escapes before letters and
uppercase ASCII before lowercase. For example, `?z=1&é=2&a=3` becomes
`?%C3%A9=2&a=3&z=1`. The display form keeps that order, `?é=2&a=3&z=1`.

Values never affect sorting. Duplicate keys retain their original order,
even when normalization makes two spellings equal, as with `%61` and `a`.

### Query escapes

[Reserved characters][reserved] can act as delimiters. A literal `/` or `;`
therefore stays distinct from `%2F` or `%3B`. Literal `+`, `%2B` and `%20`
also stay distinct. The first `=` separates a key from its value. Additional
equals signs in the value become `%3D`.

| Query | Normalized | Human-readable |
| --- | --- | --- |
| `?q=a%2fb` | `?q=a%2Fb` | `?q=a%2Fb` |
| `?q=a/b` | `?q=a/b` | `?q=a/b` |
| `?q=a=b` | `?q=a%3Db` | `?q=a%3Db` |
| `?q=%7Ehello` | `?q=~hello` | `?q=~hello` |
| `?q=%C3%A9%2F%C3%B1` | `?q=%C3%A9%2F%C3%B1` | `?q=é%2Fñ` |

## Cleaning links for sharing

### Credential removal

Set `strip_credentials=True` to remove the username and password, or a
username alone. This can change which resources a client can access.
**Query tokens and other secrets outside the authority remain visible.**

```python
from url_normalize import url_normalize

url = "https://alice:p%40ss@example.org:8443/report?token=demo"
print(url_normalize(url, strip_credentials=True))
# Output: https://example.org:8443/report?token=demo

print(url_normalize(url, strip_credentials=True, param_denylist="token"))
# Output: https://example.org:8443/report
```

For a username and password, include `//` or `https://` before the login.
With `strip_credentials=True`, `//alice:demo@example.org/report` becomes
`https://example.org/report`. The bare string `alice:demo@example.org/report`
keeps the password because `alice:` is read as a scheme.

In an HTTPS login, encode a [backslash](#hostname-boundaries) as `%5C`.
A raw backslash starts the path and can leave the password visible.

An `@` in a path or in `mailto:alice@example.org` stays in place.
When credentials are kept, [reserved characters][userinfo] such as an
embedded `@` stay escaped so the separator before the host remains clear.

```python
from url_normalize import url_humanize

print(url_humanize("https://us%C3%A9r%40example.net:p%C3%A4ss@example.com/"))
# Output: https://usér%40example.net:päss@example.com/
```

Encoded colons, slashes and brackets stay escaped, even for display.
The same rule applies when Unicode normalization (NFKC) maps a character
to a separator, as with `＠`, `＼` and `］`. For example, `p[ass` becomes
`p%5Bass` and `us＠er` becomes `us%EF%BC%A0er`.

### Fragment removal

By default, anchors, routes such as `#!/cart` and text highlights stay in
place. To share a section without a highlight, use `strip_text_fragment=True`.
To [treat links to different sections as one page][fragment], use
`strip_fragment=True`. This also removes routes.

```python
from url_normalize import url_normalize

url = "https://example.org/guide#install:~:text=Run%20pip&text=Example"
print(url_normalize(url, strip_text_fragment=True))
# Output: https://example.org/guide#install

print(url_normalize(url, strip_fragment=True))
# Output: https://example.org/guide
```

- **Highlights only.** After the first literal `:~:`, remove every
  [directive][directives] starting with the exact, case-sensitive `text=`.
  Other directives keep their order. If nothing remains, the `#` disappears
  unless `keep_empty_components=True`.
- **Entire fragment.** `strip_fragment=True` always removes the `#` and
  everything after it, even with `keep_empty_components=True`. A reference
  like `#section` becomes `""`. Encoded `%23` in paths and queries stays put.

```python
from url_normalize import url_normalize

url = "example.org/page?#section"
print(url_normalize(url, strip_fragment=True, keep_empty_components=True))
# Output: https://example.org/page?

print(repr(url_normalize("#section", strip_fragment=True)))
# Output: ''
```

Fragments keep ASCII escapes with uppercase hex digits. This keeps
`#:%7E:text=hello` from becoming an active directive. In display URLs,
`#:~:text=r%C3%A9sum%C3%A9%2Dnotes` becomes `#:~:text=résumé%2Dnotes`.
Spaces remain `%20`. Hashbang routes stay in the fragment and never move
to the query as `_escaped_fragment_`.

## Paths and relative URLs

### Default domain and scheme

A bare name is treated as a host. Start a path with `./` to keep it
relative. Use `default_domain` for paths starting with a single `/`.
Pass a hostname with an optional port, such as `example.org:8443`.
Leave out the scheme and path. Set the scheme with `default_scheme`.
With `default_domain="example.org:bad"`, the invalid port raises
`ValueError` only when the path uses that domain.

| Input | Default result | With `default_domain="example.org"` |
| --- | --- | --- |
| `/img` | `/img` | `https://example.org/img` |
| `site/img` | `https://site/img` | `https://site/img` |
| `./site/img` | `./site/img` | `./site/img` |
| `//cdn.org/img` | `https://cdn.org/img` | `https://cdn.org/img` |

```python
from url_normalize import url_normalize

print(url_normalize("/img", default_domain="example.org", default_scheme="http"))
# Output: http://example.org/img

print(url_normalize("example.com/path", default_scheme=" HTTPS: "))
# Output: https://example.com/path
```

`default_scheme` accepts a [scheme name][scheme-syntax] such as `https` or
`git+ssh`, with surrounding whitespace and one optional trailing colon.
It is lowercased and checked for every nonempty input after cleanup, even
if the URL already has a scheme. Invalid names such as `https://`, `https::`
and `""` raise `ValueError`. Other types raise `TypeError`.

### Relative references

`./`, `../`, `?` and `#` keep a reference relative, as do `.` and `..` with
or without a query or fragment. To get an absolute URL, [resolve the
reference][resolve] against a base URL first.

```python
from urllib.parse import urljoin

from url_normalize import url_normalize

path = "../images/a.png"
print(url_normalize(path))
# Output: ../images/a.png

absolute = urljoin("https://example.com/docs/page.html", path)
print(url_normalize(absolute))
# Output: https://example.com/images/a.png
```

Internal dots resolve while parents that need a base stay in place.
A leading `./` keeps an ordinary path distinct from a hostname or scheme.

```python
from url_normalize import url_normalize

print(url_normalize("../a/../../b"))
# Output: ../../b

print(url_normalize("./a/../this:that"))
# Output: ./this:that

print(url_normalize("./a/.."))
# Output: ./

print(url_normalize("?q=é#section"))
# Output: ?q=%C3%A9#section
```

With `remove_trailing_slash=True`, `./a/..` becomes `.` and `../a/..`
becomes `..`. Keep [empty delimiters][empty] if they affect later resolution.

### Path slashes and dot segments

For HTTP, HTTPS, WS, WSS, FTP, file URLs and path references, the library
resolves dot segments first, collapses repeated slashes by default, then
optionally removes trailing slashes. In `/a//../b`, the `..` removes the
empty segment, leaving `/a/b`. Encoded separators such as `%2F` stay encoded.
FTPS keeps repeated slashes and dot segments.

```python
from url_normalize import url_normalize

url = "https://example.com/a//b///"
print(url_normalize(url))
# Output: https://example.com/a/b/

print(url_normalize(url, collapse_slashes=False))
# Output: https://example.com/a//b///

print(url_normalize(url, remove_trailing_slash=True))
# Output: https://example.com/a/b

print(url_normalize(url, collapse_slashes=False, remove_trailing_slash=True))
# Output: https://example.com/a//b
```

Root paths keep their slash, including Windows drive roots (`file:///C:/`).
With collapsing disabled, `/a/..//b` becomes `/.//b` to avoid creating a
host. Likewise, `./a/..//b` becomes `.//b` and stays document-relative.

## Hosts and ports

### Hostname boundaries

HTTP, HTTPS, FTP, FTPS, WS and WSS require a host. The library repairs
missing or extra slashes before applying domain filters. This goes beyond
[RFC 3986 normalization][repairs]. A missing or blank host still causes
[an error][bad]. In `https://:443/example.net/x`, `example.net` is part
of the path. Local file URLs and path references can have an empty host.

**Backslashes.** For [HTTP, HTTPS, FTP, WS, WSS and file][special], a
literal backslash acts like `/` before the first `?` or `#`. With no
explicit scheme, `default_scheme` determines this behavior before
`default_domain` is added. FTPS and custom schemes keep their own rules.

```python
from url_normalize import url_normalize

print(url_normalize("///example.com/a"))
# Output: https://example.com/a

print(url_normalize("wss:example.com/chat"))
# Output: wss://example.com/chat

print(url_normalize(r"https://one.example\@two.example/"))
# Output: https://one.example/@two.example/
```

In the last example, the host is `one.example`, so its domain filters apply.
Use `%5C` for a literal backslash in a username, password or path segment.
A raw backslash in a query or fragment becomes `%5C`.

**File URLs.** A [Windows drive letter][drive] such as `C:` or `C|`
belongs to the path. Parent segments stop at the drive root.
In `file://c/Dir/File`, `c` is a host and its domain filters apply.

```python
from url_normalize import url_normalize

print(url_normalize(r"file://C:\Dir\File"))
# Output: file:///C:/Dir/File

print(url_normalize(r"file://C:\Dir\..\..\doc"))
# Output: file:///C:/doc
```

**Dots and Unicode.** A single trailing dot after a name disappears.
Leading dots, empty labels, repeated trailing dots and dot-only hosts
stay in place. IDNA dot equivalents (`。`, `．`, `｡`) become ASCII dots.

The library [rejects the URL][bad] if normalization leaves whitespace at
the end of the authority. For example, removing the final dot in
`example.org .` or the default port in `https://example.org :443/` would
change which host the domain filters see on a second pass.

| Host | Normalized host |
| --- | --- |
| `example.com.` | `example.com` |
| `.example.com` | `.example.com` |
| `a。。example.com` | `a..example.com` |
| `example.com..` | `example.com..` |
| `.` | `.` |

The same rules apply to `default_domain` and domain filters. An ignored
character can leave a label empty. For example, `example.%E2%80%8B.org`
becomes `example..org`. The library rejects a name if mapping removes
the entire host or introduces literal brackets.

Like [browser domain processing][idna], the library accepts labels longer
than 63 bytes. An undecodable ASCII `xn--` label stays in ASCII for display.
Validate DNS names separately if required. [URL host syntax][host-syntax]
allows a wider range of names.

Literal controls, bidirectional controls and Unicode line or paragraph
separators in a parsed host or IPv6 zone raise `UnicodeError` in the strict
functions. The CLI reports the failure without repeating the hostname.

### IPv6 addresses

Bracketed IPv6 addresses use [lowercase hexadecimal][ipv6] without leading
zeroes. The longest run of at least two zero groups becomes `::`, with
ties going to the first run. IPv4-mapped addresses use dotted decimal.

| Input host | Normalized host |
| --- | --- |
| `[2001:0DB8:0:0:0:0:0:1]` | `[2001:db8::1]` |
| `[FE80:0:0:0:0:0:0:ABCD%25EthA]` | `[fe80::abcd%25EthA]` |
| `[::FFFF:C000:280]` | `[::ffff:192.0.2.128]` |

Zone identifiers keep their case and escape spelling. Expanded and
compressed addresses match the same domain rule. IPvFuture literals
are lowercased.

### Port normalization

The library drops empty ports and their colons. It strips leading zeroes
and removes [default ports][ports]. For example, `http://example.org:0080/`
becomes `http://example.org/`, while `https://example.org:0080/` becomes
`https://example.org:80/`.

A nonempty port must contain [ASCII digits][port] only. Signs, Unicode
digits and percent-encoded digits are invalid. This applies to custom
schemes and an applied `default_domain` as well. Colons elsewhere, as in
`mailto:user:abc@example.org`, are unaffected.

The library does not check the transport's port range. For example,
`https://example.org:065536/` becomes `https://example.org:65536/`.

## Upgrading

Check the [changelog][changelog] for changes to URL parsing, domain filters
and error handling. Use the command for your installation method.

- **pip** · `python -m pip install --upgrade url-normalize`
- **uv tool** · `uv tool upgrade url-normalize`

Check the CLI version with `url-normalize --version`. If you use normalized
URLs as cache keys, rebuild affected keys from the original URLs.

## Contributing

The [contribution guide][contributing] covers the project scope, bug reports
and how to run the tests. Each Python example above runs independently
as part of the test suite.

## Changelog and license

See the [changelog][changelog] for release history. Distributed under the
[MIT License][license].

Inspired by Sam Ruby's [urlnorm.py][urlnorm].

[padding]: https://infra.spec.whatwg.org/#c0-control
[idna]: https://url.spec.whatwg.org/#idna
[host-syntax]: https://www.rfc-editor.org/rfc/rfc3986.html#section-3.2.2
[repairs]: https://www.rfc-editor.org/rfc/rfc3986.html#section-6.2.3
[special]: https://url.spec.whatwg.org/#special-scheme
[drive]: https://url.spec.whatwg.org/#windows-drive-letter
[ipv6]: https://www.rfc-editor.org/rfc/rfc5952.html#section-4
[port]: https://www.rfc-editor.org/rfc/rfc3986.html#section-3.2.3
[directives]: https://wicg.github.io/scroll-to-text-fragment/
[fragment]: https://www.rfc-editor.org/rfc/rfc3986.html#section-3.5
[reserved]: https://www.rfc-editor.org/rfc/rfc3986.html#section-2.2
[utm]: https://support.google.com/analytics/answer/10917952
[schema]: https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema
[yandex]: https://yandex.com/support/metrica/en/general/source-tags
[analytics]: https://support.google.com/analytics/answer/16479993?hl=en
[ads]: https://support.google.com/google-ads/answer/10417364?hl=en
[merchant]: https://support.google.com/merchants/answer/15191080
[meta]: https://github.com/facebook/capi-param-builder/blob/main/client_js/README.md
[microsoft]: https://learn.microsoft.com/en-us/advertising/guides/uet-conversion-api-integration
[tiktok]: https://ads.tiktok.com/help/article/tiktok-click-id?lang=en
[x]: https://business.x.com/en/help/campaign-measurement-and-analytics/conversion-tracking-for-websites
[mailchimp]: https://mailchimp.com/developer/marketing/concepts/e-commerce/
[matomo]: https://matomo.org/faq/reports/advanced-how-to-manually-build-campaign-tracking-urls/
[piwik]: https://matomo.org/faq/how-to/faq_120/
[mtm]: https://plugins.matomo.org/MarketingCampaignsReporting
[scheme-syntax]: https://www.rfc-editor.org/rfc/rfc3986.html#section-3.1
[resolve]: https://www.rfc-editor.org/rfc/rfc3986.html#section-5.2.2
[userinfo]: https://url.spec.whatwg.org/#userinfo-percent-encode-set
[urlnorm]: https://intertwingly.net/blog/2004/08/04/Urlnorm
[rules]: https://github.com/niksite/url-normalize/blob/master/url_normalize/param_allowlist.py
[ports]: https://github.com/niksite/url-normalize/blob/master/url_normalize/_schemes.py
[contributing]: https://github.com/niksite/url-normalize/blob/master/CONTRIBUTING.md
[changelog]: https://github.com/niksite/url-normalize/blob/master/CHANGELOG.md
[license]: https://github.com/niksite/url-normalize/blob/master/LICENSE
