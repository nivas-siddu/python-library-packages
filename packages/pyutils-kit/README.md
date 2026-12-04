# pyutils-kit

Small, dependency-free utilities for strings, files, dates and collections.

## Installation

```bash
pip install pyutils-kit
```

## Quickstart

```python
import pyutils_kit

print(pyutils_kit.__version__)
```

## Scope

**Does:**

- _TODO: list what this library is responsible for._

**Deliberately does not:**

- _TODO: list what is out of scope. This is the most important section for
  keeping the package small and focused._

## API

| Name | Description |
| ---- | ----------- |
| `PyutilsKitError` | Base class for every error this library raises. |
| `ConversionError` | Raised when a value can't be converted. Also a `ValueError`. |
| `to_bool(value)` | `true/yes/on/1`, `false/no/off/0`, case-insensitive. Anything else raises. |
| `to_int(value, default=...)` | Strict int conversion. Never truncates `"1.5"`, rejects bools. Returns `default` instead of raising if one is given. |
| `format_bytes(size, *, binary=False, precision=1)` | `1500` → `"1.5 kB"`; `binary=True` gives KiB, MiB, ... |
| `parse_bytes(text)` | `"1.5 GiB"`, `"10MB"`, `"512"` → bytes. Case-insensitive; only the `i` means binary. |
| `get_in(data, path, default=None, *, sep=".")` | `get_in(cfg, "db.replicas.0.host")`. Missing paths return `default`. |
| `deep_merge(base, override)` | New dict with nested dicts merged; `override` wins on conflicts. |
| `slugify(text, *, separator="-", max_length=None)` | `"Crème Brûlée"` → `"creme-brulee"`. Removes characters with no ASCII form; does not transliterate. |
| `truncate(text, max_length, *, suffix="…")` | At most `max_length` characters, suffix included; cuts at a character. |
| `parse_datetime(value, *, assume_tz=None)` | ISO 8601 → timezone-aware `datetime`; input with no timezone needs `assume_tz`. |
| `format_duration(seconds)` | `3725` → `"1h 2m 5s"`, `1.5` → `"1.5s"`, `0.45` → `"450ms"`. |
| `to_jsonable(obj)` | Dataclasses, enums, dates, `Decimal`, `UUID`, paths and sets → strict JSON values. Errors name the location, e.g. `$.a.items[2]`. |
| `JSONValue` | Type alias for what `to_jsonable` returns. |
| `mask_secret(value, *, visible=4, min_length=16, mask="…")` | `"sk-proj-…XYZ"` → `"sk…YZ"`; short secrets → `"…"`. Never shows more than a quarter. |
| `redact(data, *, keys=DEFAULT_SENSITIVE_KEYS, replacement="[REDACTED]")` | Copy of nested data with sensitive keys' values replaced. Exact match after lowercasing, `-` = `_`. |
| `DEFAULT_SENSITIVE_KEYS` | `password`, `token`, `api_key`, `authorization`, ... Extend with `DEFAULT_SENSITIVE_KEYS \| {"db_password"}`. |

## Development

This package lives in a monorepo. From the repository root:

```bash
make install                       # set up the workspace
make test                          # run all tests with coverage
make verify PKG=pyutils-kit      # build the wheel and test it in a clean env
```

## License

MIT
