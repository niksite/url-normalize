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
- Run the [tests and pre-commit checks](README.md#contributing).
- Review the full diff yourself, including any AI-generated code or tests.
