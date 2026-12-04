# Changelog

All notable changes to `pyutils-kit` are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Initial package skeleton.
- `to_bool` and `to_int`: strict conversion of config-style values; bad data
  raises the new `ConversionError` (also a `ValueError`).
- `format_bytes` and `parse_bytes`: human-readable byte sizes, decimal (kB) by
  default or binary (KiB); `parse_bytes` inverts `format_bytes`.
- `get_in` and `deep_merge`: read a nested value by path, and merge nested
  dicts without mutating either input.
- `slugify` and `truncate`: ASCII URL slugs, and length-limited text that is
  cut at a character and keeps its whitespace.
- `parse_datetime` and `format_duration`: ISO 8601 parsing that never returns
  a naive datetime, and short durations such as `"1h 2m 5s"` and `"450ms"`.
- `to_jsonable` and the `JSONValue` type: convert dataclasses, enums, dates,
  `Decimal`, sets and more into strict JSON values, with cycle detection.
- `mask_secret`, `redact` and `DEFAULT_SENSITIVE_KEYS`: show at most a quarter of
  a secret, and hide sensitive keys at any depth in nested data.
