# Contributing to url-normalize

We aim to keep normalization rules simple and results stable across releases.
Even a small change can break cache lookups or make two different URLs look
the same.

## Before you start

- **Bug fixes.** We welcome fixes when a valid URL normalizes incorrectly
  or the result differs from [documented behavior](README.md#normalization-behavior).
  Fixes take priority when normalization loses data, changes a URL's
  destination or creates a security risk.
- **Idempotence.** If normalizing a supported URL twice with the same options
  gives a different result than normalizing it once, please show both results.
- **Malformed URLs.** We consider fixes when the problem affects a real
  application or when the fix simplifies the code without changing how
  supported URLs are handled.
- **New options.** Explain what you're trying to do and why the existing
  options fall short.

Unsure whether a change fits?
[Open an issue](https://github.com/niksite/url-normalize/issues/new) to discuss
it first.

## Pull request checklist

- Show the input, the current result and the expected result in a short
  example. Explain why the difference matters. Use fictional URLs and credentials.
- Add regression tests that demonstrate the bug and verify the fix.
- Describe notable changes and their impact under
  [Unreleased](CHANGELOG.md#unreleased) in the changelog.
- Run the [tests and pre-commit checks](#running-checks).
- Review the full diff yourself, including any AI-generated code or tests.

## Running checks

From the repository root, install the development dependencies and run the
checks with [uv](https://docs.astral.sh/uv/).

```sh
uv sync --locked --extra dev
uv run --locked --extra dev python -m pytest
uv run --locked --extra dev pre-commit run --all-files
```

- **Tests.** We require 100% statement and branch coverage. Exercising
  both sides of a decision, such as enabling and disabling query sorting,
  cannot cover every input. Include an exact-output regression test for a fix.
- **README examples.** Pytest runs each fenced `python` block independently.
  Include imports and label each line of expected output with `# Output:`
  followed by a space. Check shell commands and tables separately.
- **Type checking.** Pre-commit runs ty on the package and the public API
  examples in [tests/typing](tests/typing). The examples use
  `typing.assert_type` for strings, `None`, optional values and narrowed
  inputs. Run `uv run --locked --extra dev ty check` to check the minimum
  supported Python version across all platforms.
- **Property tests.** [Hypothesis](tests/test_url_properties.py) generates
  200 HTTP(S) cases per property for idempotence, display round trips and
  empty components. Another 200 relative references check stability, slash
  options and whether a scheme or authority appears unexpectedly. Generation
  is deterministic for a given Python version, Hypothesis version and test.
  Add the minimized case as an explicit regression test when fixing a failure.

[CI](.github/workflows/ci.yml) tests Python 3.11 through 3.15 on Linux,
macOS and Windows with locked dependencies. Twice a month, it also runs
the tests on Linux with Python 3.15 and the newest compatible runtime
dependencies.
