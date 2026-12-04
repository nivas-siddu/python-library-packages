# pyutils-kit

Small, dependency-free helpers for the jobs that keep coming back: reading
config values strictly, formatting numbers and text for people, working with
nested data, and logging it as safe, strict JSON.

## Installation

```bash
pip install pyutils-kit
```

## Quickstart

Read layered config, convert its strings strictly, and keep secrets out of
logs:

```python
import json

from pyutils_kit import (
    ConversionError,
    deep_merge,
    format_bytes,
    format_duration,
    get_in,
    mask_secret,
    parse_bytes,
    parse_datetime,
    redact,
    slugify,
    to_bool,
    to_int,
    to_jsonable,
)

defaults = {
    "db": {"host": "localhost", "port": "5432"},
    "debug": "no",
    "upload_limit": "10 MB",
}
overrides = {"db": {"host": "db.internal", "password": "hunter2"}, "debug": "yes"}
config = deep_merge(defaults, overrides)  # nested dicts merged, inputs untouched

print(get_in(config, "db.host"))  # db.internal
print(to_int(get_in(config, "db.port")))  # 5432
print(to_bool(config["debug"]))  # True
print(parse_bytes(config["upload_limit"]))  # 10000000
print(redact(config))
# {'db': {'host': 'db.internal', 'port': '5432', 'password': '[REDACTED]'},
#  'debug': 'yes', 'upload_limit': '10 MB'}
print(mask_secret("sk-proj-1234567890abcdefXYZ"))  # sk…YZ
```

Bad data fails loudly with `ConversionError`, which is also a `ValueError`,
instead of being guessed at:

```python
try:
    to_int("1.5")
except ConversionError as exc:
    print(exc)  # cannot convert '1.5' to int: not a whole number
```

Format values for people, and turn rich Python objects into strict JSON:

```python
event = {
    "slug": slugify("Crème Brûlée Recipe"),
    "started": parse_datetime("2026-12-04T10:15:00Z"),
    "size": format_bytes(1_536_000),
    "took": format_duration(3725),
}
print(json.dumps(to_jsonable(event)))
# {"slug": "creme-brulee-recipe", "started": "2026-12-04T10:15:00+00:00",
#  "size": "1.5 MB", "took": "1h 2m 5s"}
```

The three blocks run in order as one script.

## Scope

**Does:**

- **Convert config-style strings strictly:** `to_bool`, `to_int`,
  `parse_bytes` and `parse_datetime` raise `ConversionError` rather than
  guess. `"1.5"` is not an int, `"y"` is not a bool, and a timestamp with no
  timezone needs `assume_tz`.
- **Format values for people:** `format_bytes`, `format_duration`, `slugify`
  and `truncate`, with the rounding and boundary cases handled (`999_999`
  bytes is `"1.0 MB"`, never `"1000.0 kB"`).
- **Read and merge nested data:** `get_in` reads a path such as
  `"db.replicas.0.host"`, and `deep_merge` layers config without mutating
  either input.
- **Prepare data for JSON logs:** `to_jsonable` converts dataclasses, enums,
  dates, `Decimal`, sets and more into strict JSON; `redact` and
  `mask_secret` keep secrets out of the output.
- **Stay small:** no runtime dependencies, fully typed (`py.typed`), Python
  3.11 and later.

**Deliberately does not:**

- **Wrap standard-library one-liners.** Use `datetime.now(UTC)`,
  `list(dict.fromkeys(items))`, `itertools.batched` and
  `hashlib.file_digest` directly.
- **Transliterate.** `slugify` folds accents (`"é"` → `"e"`) but removes
  letters with no ASCII form, so `"Straße"` gives `"strae"` and Chinese or
  Cyrillic text gives `""`. Use a `unidecode`-based slugify for that.
- **Detect secrets.** `redact` hides the values under the key names you give
  it, matched exactly: `db_password` is hidden only if you add it to `keys`.
  It does not scan free text.
- **Validate emails or URLs**, which a regex gets wrong; use a dedicated
  parser.
- **Manage time zones.** Pass a `zoneinfo.ZoneInfo` as `assume_tz` when you
  need one.
- **Load configuration, retry, or time code.** It works on values you have
  already loaded.

## API

| Name | Description |
| ---- | ----------- |
| `PyutilsKitError` | Base class for errors caused by bad input data. Misusing the API, such as passing a wrong argument type, raises the built-in `TypeError` or `ValueError` instead. |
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
