# Changelog

All notable changes to `pyutils-kit` are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Initial package skeleton.
- `to_bool` and `to_int`: strict conversion of config-style values; bad data
  raises the new `ConversionError` (also a `ValueError`).
