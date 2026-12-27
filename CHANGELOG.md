# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [4.1.0] - 2026-12-26

### Upgrade notes

The [URL parsing fixes](README.md#hostname-boundaries) in 4.1 can change
which host a URL points to and which domain filters apply. Use `%5C` for
a literal backslash in a username, password or path segment.

If you use normalized URLs as cache keys, recompute affected keys from the
original URLs. Windows `file:` URLs and links processed with the opt-in
tracking preset can also produce different keys.

`url_normalize()` and `url_humanize()` now raise `ValueError` for the
following inputs, some of which 4.0 accepted.

- A required host is missing or blank.
- Unicode mapping removes the entire hostname or introduces brackets.
- Removing a final dot, an ignored character or a port exposes whitespace
  at the end of the authority.

Use `try_normalize()` or `try_humanize()` to
[get `None` for these inputs](README.md#handling-malformed-urls). The CLI
reports errors and exits with status 1 after processing any remaining lines.

### Added

- [`try_normalize()` and `try_humanize()`](README.md#handling-malformed-urls)
  return `None` when normalization rejects a URL. They accept the same
  options as `url_normalize()` and `url_humanize()` and preserve successful
  results, including `""`. Errors in settings or filter rules still raise.
- [`strip_credentials=True`](README.md#credential-removal) or
  `--strip-credentials` removes the username and password from the URL
  authority. Secrets elsewhere in the URL remain.
- [`strip_text_fragment=True`](README.md#fragment-removal) or
  `--strip-text-fragment` removes text highlights while keeping anchors and
  other fragment directives. Both new options are off by default.
- Without a URL argument, the [CLI](README.md#command-line-usage) reads one
  UTF-8 URL per line from a pipe or redirected file. It skips blank lines,
  including those with byte order marks. It reports invalid lines by number,
  continues with the remaining URLs and exits with status 1 if any line failed.

### Changed

- Repair missing or extra slashes before WebSocket hosts. For example,
  `wss:///example.com/chat` now becomes `wss://example.com/chat`, so domain
  filters apply to `example.com`.
- The opt-in tracking preset (`remove_tracking_params=True` or
  `--remove-tracking-params`) now also removes `ymclid`, `ysclid`, `yzclid`,
  `yqrid`, `_openstat`, `mc_tc`, `mtm_cpn` and `mtm_clid`.

### Fixed

- [Humanization](README.md#human-readable-urls) now decodes readable text
  around escaped path delimiters and keeps `%25` intact in paths, queries
  and credentials. For example, `/r%C3%A9sum%C3%A9/a%2Fb/50%25` displays as
  `/résumé/a%2Fb/50%25`. Spaces at the end of a display URL stay encoded
  as `%20` so browsers keep the intended path or query. Normalized URLs
  are unchanged.
- Keep pipes and carets escaped in displayed paths and queries, along with
  backticks and braces in queries. Browsers can send these characters
  literally in a query. In a path, decoding `/D%7C/` to `/D|/` can switch
  drives when resolving a link against a `file:` URL.
- Reject HTTP, HTTPS, FTP, FTPS, WS and WSS URLs with a missing or blank
  host. Previously, normalizing `https://:443/example.net/x` produced
  `https:///example.net/x`, which a browser could interpret as a request to
  `example.net`.
- Reject URLs when removing a final dot, an ignored character or a port
  exposes whitespace at the end of the authority. Previously, a link such
  as `///example.org ./report?token=demo` could display a query parameter
  that a domain rule for `example.org` had denied.
- Treat literal backslashes as slashes before the query or fragment in
  HTTP, HTTPS, FTP, WS, WSS and file URLs. For example,
  `https://one.example\@two.example/` now normalizes to
  `https://one.example/@two.example/`, keeping `one.example` as the host.
- Reject hostnames that become empty or acquire literal brackets during
  Unicode mapping. For example, `https://exam［ple.org/` previously normalized
  to `https://exam[ple.org/`, which `url_humanize()` could not parse.
- Accept long ASCII and internationalized hostname labels and preserve the
  dots around ignored Unicode characters. For example,
  `https://example.%E2%80%8B.org/` now becomes `https://example..org/`.
  This can change domain filtering and stored keys for escaped hostnames.
- Preserve Windows drives in file URLs. `file://C:\Dir\File` becomes
  `file:///C:/Dir/File` with an empty host, so server-specific filters no
  longer apply. Parent segments stop at the drive root, keeping paths on
  different drives distinct. The root keeps its slash even with
  `remove_trailing_slash=True`.
- Accept square brackets and characters that normalize to URL separators
  under Unicode NFKC in usernames and passwords. The library and CLI keep
  them escaped, even for display. For example,
  `https://user:p[ass@example.org/` becomes `https://user:p%5Bass@example.org/`.
- Ignore trailing C0 controls and spaces when the URL ends at a host or
  port. For example, `"https://example.org:443\x00"` now becomes
  `https://example.org/`. Trailing path, query and fragment data is preserved.
- Normalize `///example.com/a` to `https://example.com/a` in one pass so
  domain filters see the host immediately. This also applies when the
  default scheme is HTTP, FTP, FTPS, WS or WSS.
  [#48](https://github.com/niksite/url-normalize/issues/48)
- Ignore a leading byte order mark (`U+FEFF`) so a URL read from a file
  keeps its intended host. For example, `"\ufeffhttps://example.org/x"` now
  normalizes to `https://example.org/x` instead of
  `https://https/example.org/x`.

## [4.0.0] - 2026-11-18

### Upgrade notes

Normalized URLs can change in 4.0.0. Rebuild persisted cache keys and
deduplication identifiers from original URLs; information discarded by earlier
versions cannot always be recovered. Review custom allowlists because hostname
and escaped-parameter matching also change.

See the [README](README.md#python-api) for detailed behavior, examples and
[CLI options](README.md#command-line-usage).

### Changed

- **BREAKING:** Resolve dot segments before collapsing slashes: `/a//../b` now
  becomes `/a/b` instead of `/b`.
- **BREAKING:** Preserve explicit relative references such as
  `../images/a.png`, `./a`, `?q=1` and `#section`, without adding a scheme or
  hostname.
- **BREAKING:** Preserve hashbang fragments (`#!/route`) instead of converting
  them to `_escaped_fragment_` query parameters. Keep literal fragment syntax
  and existing ASCII escapes intact. Callers needing legacy hashbang
  conversion must implement it explicitly.
- **BREAKING:** Preserve leading and empty hostname labels, repeated trailing
  dots and dot-only hosts. A single trailing dot is still removed from other
  hosts.
- **BREAKING:** Canonicalize IPv6 addresses using zero compression and
  dotted-decimal IPv4-mapped suffixes. Preserve zone identifiers. The same
  spelling applies to default domains and filter domain keys.
- **BREAKING:** Reject literal display controls in parsed hosts, including
  IPv6 zone identifiers, with `UnicodeError` (a `ValueError` subclass). CLI
  errors omit the unsafe hostname.
- **BREAKING:** Preserve reserved-character escapes in query names and values,
  including during humanization and filter matching: `a/b` and `a%2Fb` remain
  distinct.
- **BREAKING:** Reject nonempty ports containing anything except ASCII digits
  with `ValueError`; the CLI exits with status 1. Numeric port ranges remain
  unchecked.
- **BREAKING:** Validate `default_scheme` for inputs that remain nonempty
  after cleanup, even when unused. Accept whitespace, case differences and one
  trailing colon; malformed strings raise `ValueError`, and non-string values
  raise `TypeError`.
- **BREAKING:** A custom allowlist now enables filtering without
  `filter_params=True` or CLI `-f`. Empty lists/maps remove all query
  parameters. To disable filtering, omit the rule or use
  `param_allowlist=None` with `filter_params=False`.
- **BREAKING:** Treat string allowlist rules, including domain-specific rules,
  as one complete name: `"id"` selects `id`. Use a collection for multiple
  names; the CLI retains its comma-separated syntax.

### Added

New options apply to both Python APIs, with corresponding CLI flags:

- `collapse_slashes` controls repeated path slashes; it defaults to `True`.
  Use `False` or CLI `--no-collapse-slashes` to preserve them.
- `remove_trailing_slash=True` removes trailing path slashes while retaining
  the root `/`.
- `keep_empty_components=True` retains empty `?` and `#` delimiters, including
  after filtering. Empty query fields are still removed.
- `param_denylist` removes named parameters without an enable flag; denied
  names override allowed names.
- `remove_tracking_params=True` removes the built-in set of tracking parameter
  names, including `ttclid` and `srsltid`.
- `sort_query=True` sorts by normalized query key while preserving
  repeated-value order and `flag` versus `flag=`.
- `strip_fragment=True` removes the whole fragment, overriding empty-fragment preservation.

Custom filters also accept reusable sequences, sets and domain mappings.
Return types now distinguish string inputs (`str`) from `None`.

### Fixed

- Preserve explicit empty authorities in custom URLs such as
  `unix:///tmp/service.sock` and retain custom schemes when an opaque path
  begins with an escaped port number.
- Use the original label case for IDNA processing and recognize
  percent-encoded DNS names in URL hosts and domain rules. Domain rules ignore
  one leading `www.` consistently.
- Preserve percent escapes inside IPv6 zone identifiers and omit the authority
  from URL parsing errors.
- Bound the number of whole-URL checks when humanizing queries with a mix of
  readable and double-encoded fields.
- Normalize empty WebSocket paths to `/`: `wss://example.com?room=1` becomes `wss://example.com/?room=1`.
- Keep reserved credential escapes such as `%40` encoded in humanized URLs,
  avoiding an extra literal `@` in the authority.
- Keep bidirectional controls and Unicode line/paragraph separators encoded in
  humanized output while retaining readable multilingual text.
- Handle heavily zero-padded and long numeric ports without integer-conversion errors.
- Improve normalization and humanization performance, especially for long queries.
- Support custom CLI output streams without a callable `reconfigure` method.

## [3.1.0] - 2026-10-28

### Upgrade notes

Python 3.11 or newer and `idna>=3.20` are now required. Python 3.10 users must
upgrade Python before installing this release.

Remove the `charset` keyword from calls to `url_normalize()` and
`url_humanize()`, and remove `-c` / `--charset` from CLI commands. These
options have been removed; Unicode URL characters always use UTF-8 percent
encoding.

Hosts ending in Unicode equivalents of a dot now normalize without a trailing
dot on the first pass. Query filtering now retains explicitly allowed names
containing Unicode or spaces. If normalized URLs are used as cache keys or
deduplication identifiers, review stored keys and re-normalize the original
URLs where available.

### Changed

- **BREAKING:** Drop support for end-of-life Python 3.10; Python 3.11 or newer
  is required.
- **BREAKING:** Remove the legacy `charset` API argument and `-c` /
  `--charset` CLI option.
- Declare Python 3.15 support in package metadata.
- Require `idna>=3.20`.

### Fixed

- Write CLI error diagnostics in UTF-8, including Unicode arguments on Windows.
- Strip trailing Unicode IDNA label separators from hosts and custom allowlist
  domain keys in one normalization pass.
- Normalize allowlisted query parameter names consistently with URL query
  keys, including Unicode and spaces, while keeping literal plus signs,
  encoded plus signs, and encoded spaces distinct.

### Internal

- Refresh dependencies, pre-commit hooks, and GitHub Actions.
- Use the committed dependency lockfile for CI checks and tests.
- Test every supported Python version from 3.11 through 3.15 on Linux, macOS,
  and Windows.
- Make `uv` run CI tests with the Python interpreter selected by the matrix.
- Run `pytest` as a Python module so coverage measures the checkout instead of
  an installed copy.

## [3.0.1] - 2026-09-22

### Upgrade notes

Normalization fixes change canonical output for some URLs, including encoded
delimiters, query plus signs, explicit empty query values, and trailing
spaces. If normalized URLs are used as cache keys or deduplication
identifiers, review stored keys and re-normalize the original URLs where
available; information discarded by earlier normalization cannot be recovered
from those normalized values alone.

### Fixed

- Preserve invalid UTF-8 percent-encoded octets instead of replacing them with
  U+FFFD; valid UTF-8 still normalizes to NFC.
- Preserve percent-encoded reserved characters in paths, keeping values such
  as `a%2Fb` distinct from `a/b`.
- Preserve encoded plus signs (`%2B`) in query parameters and explicit empty
  values such as `flag=`.
- Normalize Unicode and unsafe characters in URL credentials while preserving
  encoded delimiters; correctly separate credentials containing `@` from the
  host.
- Correctly parse bracketed IPv6 hosts and ports, lowercase IPv6 addresses,
  and preserve zone identifier case.
- Recognize long and custom URL schemes, protocol-relative URLs, and bare
  domains or `localhost` with numeric ports.
- Remove leading whitespace and parser-ignored control characters before
  applying default domains and detecting URL schemes, preserving the intended
  destination.
- Trim trailing authority whitespace without discarding trailing spaces or
  punctuation belonging to paths, query values, or fragments.
- Convert hashbang fragments (`#!`) into a single escaped query parameter,
  preserving existing parameters and leaving ordinary fragments intact.
- Match query parameter allowlists against normalized hosts and equivalent
  custom domain keys, including Unicode/Punycode aliases, case variants, and
  trailing dots. Exact canonical keys take precedence over aliases.
- Decode IDNA host output as ASCII regardless of the `charset` argument.
- Keep encoded backslashes and C0/C1 control characters encoded in
  `url_humanize()` output, and retain the normalized URL when a decoding
  candidate cannot be parsed.
- Resolve query parameter allowlists once per URL to avoid repeated domain
  alias scans for each parameter.

### Documentation

- Correct normalization examples and clarify that parameter filtering uses
  allowlists, unknown domains have no default allowed parameters, and Unicode
  URL data uses UTF-8 percent encoding regardless of `charset`.

### Internal

- Enforce 100% statement coverage in the test suite and expand regression
  coverage for URL component handling.

## [3.0.0] - 2026-04-24

### Added

- Add `url_humanize()` and `url-normalize --humanize`/`-H` to convert
  normalized URLs to readable display URLs while preserving normalization
  round trips (#4).

### Changed

- **BREAKING:** Updated minimum Python version to 3.10 to match currently
  supported Python versions.

### Fixed

- Stop passing the deprecated `transitional` argument to `idna.encode()` (#43).
- Updated project license metadata to the current SPDX string format to
  resolve setuptools deprecation warnings (#39).

## [2.2.1] - 2025-04-26

### Added

- Include `py.typed` marker file for PEP 561 compatibility.

## [2.2.0] - 2025-03-30

### Added

- New `default_domain` parameter to support absolute paths with domain names (#22)

### Fixed

- Handle URLs with missing slashes correctly (#19)
- Fix decoding of reserved characters in URL paths (#25)
- Fix Twitter hashtag encoding in query parameters (#31)

### Internal

- Update CI configuration to use uv from PATH

## [2.1.0] - 2025-03-30

### Added

- New command-line interface (`url-normalize`) with support for:
  - Version information (`--version`, `-v`)
  - Charset selection (`--charset`, `-c`)
  - Default scheme override (`--default-scheme`, `-s`)
  - Query parameter filtering (`--filter-params`, `-f`)
  - Custom allowlist for query parameters (`--param-allowlist`, `-p`)

### Fixed

- Do not encode equals sign in fragment (Fixes #36)

### Internal

- Add GitHub Action to publish package to PyPI using uv

## [2.0.1] - 2025-03-29

### Fixed

- Reverted license format in pyproject.toml to maintain Python 3.8
  compatibility with older setuptools versions

## [2.0.0] - 2025-03-29

### Added

- Query parameter filtering functionality
- Parameter allowlist feature for controlling accepted query parameters
- IDNA 2008 support via `idna` package

### Changed

- **BREAKING:** Switch default scheme from 'http' to 'https'
- **BREAKING:** Migrated IDNA handling to use IDNA 2008 with UTS46 processing
- **BREAKING:** Updated minimum Python version to 3.8 (removed Python 2.7 support)
- **BREAKING:** Removed sort_query_params option as it was incorrect - query
  parameter order is semantically meaningful and cannot be changed
- Enhanced query normalization with parameter filtering support
- Updated URL cleanup to support new filtering features
- Changed host normalization to handle each domain label separately

### Internal

- Refactored code organization for improved maintainability:
  - Split url_normalize.py into separate function modules
  - Moved each normalization function to its own file
  - Reorganized constants to their relevant modules
  - Maintained backward compatibility and test coverage
- Added pre-commit hooks for code quality and linting
- Dedicated CHANGELOG.md file
- Increased test coverage requirement to 100%
- Migrated from Travis CI to GitHub Actions for testing across multiple Python versions
- Moved pytest configuration from tox.ini to pyproject.toml
- Removed Travis CI configuration in favor of GitHub Actions
- Semantic versioning compliance
- Upgraded project structure to modern Python packaging standards using pyproject.toml

## [1.4.3] - 2024-02-15

### Added

- LICENSE file

## [1.4.2]

### Added

- Optional param `sort_query_params` (True by default)

## [1.4.1]

### Added

- Param `default_scheme` to url_normalize ('https' by default)

## [1.4.0]

### Changed

- Code refactoring and cleanup

## [1.3.3]

### Added

- Support for empty string and double slash urls (//domain.tld)

## [1.3.2]

### Added

- Cross-version compatibility: same code supports both Python 3 and Python 2

## [1.3.1]

### Added

- Python 3 compatibility

## [1.2.1]

### Changed

- PEP8 compliance improvements
- Setup.py improvements

## [1.1.2]

### Added

- Support for shebang (#!) urls

## [1.1.1]

### Changed

- Using 'http' schema by default when appropriate

## [1.1.0]

### Added

- Handling of IDN domains

## [1.0.0]

### Changed

- Code PEP8 compliance

## [0.1.0]

### Added

- Initial release
- Forked from Sam Ruby's urlnorm.py
