# pyutils-kit: design

Status: **agreed for 0.1.0.** Some decisions are still open; see the end of
this document. This file records *why* the API looks the way it does.
README.md covers *how* to use it.

## Goals

- A small, dependency-free set of helpers for problems that keep recurring.
  Each helper encodes a decision or handles edge cases that a one-line
  inline version usually gets wrong.
- 0.1.0 ships 13 functions, each fully typed, documented and tested.
- Several helpers are built to be reused by later packages in this repo.
  `to_jsonable`, `mask_secret` and `redact` are what JSON logging and config
  display will need.

## Decisions

### 1. Import from the top level; modules are private

Users write `from pyutils_kit import slugify`. Implementation modules are
underscored (`_text.py`, `_sizes.py`, ...), and `__init__.py` re-exports the
public names and lists them in `__all__`.

- **Why:** once a module is public, its file layout is part of the API
  forever. Keeping the modules private means functions can be moved between
  files without breaking anyone. Only `__init__.py` has to stay stable.
- **Tradeoff:** there is one flat namespace, so names must describe
  themselves (`format_bytes`, not `format`).
- **Precedent:** `toolz` uses a flat API. `boltons` uses public submodules
  and is tied to its file layout.

### 2. Two kinds of error

| Cause | Raises | Example |
| ----- | ------ | ------- |
| Bad input data | `ConversionError(PyutilsKitError, ValueError)` | `to_int("abc")` |
| API misuse | built-in `ValueError` / `TypeError` | `truncate(s, max_length=-1)` |

`ConversionError` also inherits `ValueError`, so code that already catches
`ValueError` keeps working. Misuse is a bug in the caller's code, not a
condition to handle at runtime, so it uses the standard library's
convention. This rule is in `docs/package-standards.md`.

### 3. Don't wrap standard-library one-liners

A helper has to earn its place by encoding a decision or handling edge
cases. These were left out because the standard library already covers
them:

| Not included | Use instead |
| ------------ | ----------- |
| `utc_now()` | `datetime.now(UTC)` |
| `normalize_whitespace()` | `" ".join(text.split())`. A bare `split()` already splits on all Unicode whitespace, including ` `. |
| `dedupe()` | `list(dict.fromkeys(items))` (keeps order) |
| file hashing | `hashlib.file_digest` (3.11+) |
| chunking | `itertools.batched` (3.12+) |

`truncate` stays. `textwrap.shorten` behaves differently: it cuts at word
boundaries and collapses whitespace. `to_bool` stays as well, because
`distutils.util.strtobool` was removed in Python 3.12.

### 4. Don't overlap the other packages in this repo

Helpers that belong to another package are left out of this one, so that
package's scope stays whole:

| Left out of pyutils-kit | Belongs to |
| ----------------------- | ---------- |
| environment and config helpers | `pyconfig-kit` |
| retry and timing decorators | the retry package |
| timers and benchmarking | `pyperf-kit` |

## Layout

```
src/pyutils_kit/
├── __init__.py          # the public API: re-exports + __all__
├── exceptions.py        # public: PyutilsKitError, ConversionError
├── _text.py             # slugify, truncate
├── _sizes.py            # format_bytes, parse_bytes
├── _dates.py            # parse_datetime, format_duration
├── _mappings.py         # get_in, deep_merge
├── _conversion.py       # to_bool, to_int
├── _serialization.py    # to_jsonable
└── _redaction.py        # mask_secret, redact
```

The tests mirror this layout: `tests/test_text.py`, `tests/test_sizes.py`,
and so on. Don't name a module after a standard-library module. This
includes private CPython modules: `_json.py` clashes with CPython's `_json`,
which is why the serialization module is `_serialization.py`. Ruff's `A`
rules enforce this.

## Public API (0.1.0)

```python
# _text.py
def slugify(text: str, *, separator: str = "-", max_length: int | None = None) -> str
def truncate(text: str, max_length: int, *, suffix: str = "…") -> str

# _sizes.py
def format_bytes(size: int, *, binary: bool = False, precision: int = 1) -> str
def parse_bytes(text: str) -> int

# _dates.py
def parse_datetime(value: str, *, assume_tz: tzinfo | None = None) -> datetime
def format_duration(seconds: float) -> str

# _mappings.py
def get_in(data: Mapping[str, Any] | Sequence[Any], path: str | Sequence[str | int],
           default: Any = None, *, sep: str = ".") -> Any
def deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> dict[str, Any]

# _conversion.py  (to_int uses @overload so the return type follows `default`)
def to_bool(value: str | int | bool) -> bool
def to_int(value: object, default: int | None | _Missing = MISSING) -> int | None

# _serialization.py
JSONValue = bool | int | float | str | list["JSONValue"] | dict[str, "JSONValue"] | None
def to_jsonable(obj: object) -> JSONValue

# _redaction.py
DEFAULT_SENSITIVE_KEYS: frozenset[str]   # password, secret, token, api_key, authorization, ...
def mask_secret(value: str, *, visible: int = 4, min_length: int = 16, mask: str = "…") -> str
def redact(data: Any, *, keys: Iterable[str] = DEFAULT_SENSITIVE_KEYS,
           replacement: str = "[REDACTED]") -> Any
```

## Contracts and required tests

| Function | Contract | Must be tested |
| -------- | -------- | -------------- |
| `slugify` | Fold accented characters to ASCII (NFKD), lowercase, collapse each run of characters that are not letters or digits into one separator, strip separators at the ends. Characters with no ASCII decomposition (CJK, Cyrillic, `ß`, `ø`) are removed, not transliterated and not replaced by a separator: `"Straße"` → `"strae"`, and `"Tokyo東京2026"` → `"tokyo2026"`. For transliteration, use a `unidecode`-based slugify. `separator` may be empty or several characters, but must not contain letters or digits. `max_length` cuts at a character, then strips any trailing separator, even a partial one. | `"Crème Brûlée"` → `"creme-brulee"`; input that is entirely CJK gives `""` (document this); cutting at `max_length` leaves no trailing separator; compatibility characters fold (`"ﬁ"` → `"fi"`, fullwidth → ASCII); idempotent; a separator with a letter or digit, or `max_length < 1`, raises `ValueError`; a non-`str` argument raises `TypeError` |
| `truncate` | Result is at most `max_length` characters, suffix included; cuts at a character, not a word (unlike `textwrap.shorten`). Length is `len()`, which counts code points, so a cut can separate a letter from a combining accent. Arguments are validated before the length check, so misuse fails even when the text fits. | `max_length < len(suffix)` raises `ValueError`; text that already fits is returned unchanged, including at exactly `max_length`; whitespace is kept as is (no stripping before the suffix, no collapsing); a negative `max_length` raises `ValueError` even with `suffix=""`; a non-`str` text raises `TypeError` |
| `format_bytes` | `1500` → `"1.5 kB"`; with `binary=True`, `1536` → `"1.5 KiB"`. Units run from B to YB (or YiB); larger values stay in the largest unit (`"1000.0 YB"`). Whole bytes have no decimals (`"999 B"`), and `precision` applies only to larger units. | **Rounding at unit boundaries:** with `binary=True`, `1048575` gives `"1.0 MiB"`, never `"1024.0 KiB"`; where the boundary falls depends on `precision`. `bool`, `float` and `str` are rejected with `TypeError`. A negative size or a negative `precision` raises `ValueError`. |
| `parse_bytes` | Inverse of `format_bytes`: `"1.5 GiB"`, `"10MB"`, `"512"` → `int`. Input is a non-negative ASCII decimal number (fraction allowed, no exponent, no `_`), optional whitespace, then an optional unit. Only the `i` selects binary units, so `"KB"` means 1000. A bare prefix such as `"10K"` is ambiguous and is rejected. Arithmetic is exact (no `float`), and the result is rounded to the nearest byte. | Case and whitespace are tolerated; an unknown unit raises `ConversionError`; `"1.5 YB"` is exact; round trip: `parse_bytes(format_bytes(n))` is within 5% of `n` at the default precision, and exact below 1 kB; a non-`str` argument raises `TypeError` |
| `parse_datetime` | Never returns a naive datetime (one with no timezone attached). Accepts ISO 8601 as `datetime.fromisoformat` does on Python 3.11 (`T` or space separator, basic format, fractional seconds), after stripping surrounding whitespace. A date with no time (`"2026-12-04"`) is rejected, even with `assume_tz`: `fromisoformat` would silently make it midnight. `assume_tz` is attached to a naive input's wall-clock time (`replace`, not `astimezone`) and is ignored when the input has its own offset. | a trailing `Z`; input without a timezone and without `assume_tz` raises `ConversionError`; the input's offset is kept, not converted to UTC; `assume_tz` follows daylight saving with `zoneinfo`; invalid dates, leap seconds and non-ISO formats raise `ConversionError` with the original error chained; a non-`str` value or a non-`tzinfo` `assume_tz` raises `TypeError` |
| `format_duration` | `3725` → `"1h 2m 5s"`; `0.45` → `"450ms"`. Under 1 s: whole milliseconds. From 1 s to under 1 min: seconds with one decimal (`"1.5s"`). From 1 min: whole `d`/`h`/`m`/`s` units, zero units left out (`"1h 5s"`); days are the largest unit. `0` is `"0s"`. The value is rounded once, before the format is chosen. | `59.9996` never prints `"60s"` (it is `"1m"`), and rounding carries at every boundary (`0.9996` → `"1.0s"`, `3599.6` → `"1h"`); zero; a negative value, NaN or infinity raises `ValueError`; `bool`, `str` and `timedelta` raise `TypeError` |
| `get_in` | Walk nested dicts and lists: `get_in(d, "a.items.0.id")`. Works on any `Mapping` and any `Sequence` except `str`, `bytes` and `bytearray`, which are never indexed into. A segment indexes a sequence only if it is a non-negative int or a string of ASCII digits; negative indices are not supported. A key whose value is `None` returns `None`, not `default`. Keys are looked up without `[]` on a miss, so a `defaultdict` gains no keys. | a list index given as a string; a missing key or out-of-range index returns `default`; keys that contain dots work via the sequence form `["a.b", "c"]`. Misuse: an empty path, an empty segment in the dotted form (`"a..b"`) or an empty `sep` raises `ValueError`; a path that is not a `str` or sequence, or a segment that is a `bool`, `float` or `None`, raises `TypeError` |
| `deep_merge` | Return a new dict; nested dicts are merged; lists and all other values are replaced. Accepts any `Mapping`; every mapping in the result is a new plain `dict`, so changing the result never changes an input. Other values, lists included, are shared, not copied. `None` in `override` is a value, not a deletion. Keys keep `base` order, then new `override` keys. | neither input is mutated; a conflict between a dict and a non-dict; a mapping present on only one side is still copied; a non-mapping argument raises `TypeError` |
| `to_bool` | `true/false/yes/no/on/off/1/0`, case-insensitive | `"maybe"` raises `ConversionError`; the int `2` raises `ConversionError` |
| `to_int` | Raise on bad input unless `default` is given. Accepts only `int`, `float` (whole numbers only) and `str` (ASCII digits with an optional sign, surrounding whitespace ignored) | `default=None` works (this is why `MISSING` is a sentinel); `"1.5"` raises rather than truncating; `True` is rejected; `"1_000"` and non-ASCII digits such as `"٤٢"` are rejected, though `int()` accepts them; `Decimal` and `Fraction` are rejected, even whole ones |
| `to_jsonable` | Recursively convert to a value that `json.dumps` accepts without a custom encoder. `datetime`/`date`/`time` → ISO 8601 string. **`Decimal` → string, never float.** `UUID` and `Path` → string. `Enum` → its `.value`, converted recursively. Dataclasses → dict. `set`/`frozenset` → list, sorted after conversion where the values compare, otherwise in any order. Tuples and other sequences (not `str`/`bytes`) → list. Any `Mapping` → `dict`; keys must be strings (`json.dumps` would silently stringify `1`). A naive `datetime` and NaN or infinity (`float` or `Decimal`) raise (decisions 3 and 4); a naive `time` is fine, since a time of day is not a point in time. `bytes`, `timedelta` and other types without one obvious JSON form raise. Error messages give the location as a path such as `$.a.items[2]`. Every input is data, so all failures are `ConversionError`. Containers in the result are new; the input is never mutated. `JSONValue` is exported for annotations. | `Decimal("0.1")` → `"0.1"`; nested dataclass holding a set holding an Enum; NaN and infinity follow the agreed policy; an unsupported type raises `ConversionError` naming the type and where in the structure it was found; a self-referencing structure raises `ConversionError` instead of `RecursionError`, while the same object appearing twice without a cycle is fine; IntEnum/StrEnum become plain `int`/`str`; a dataclass *class* is rejected; the output passes `json.dumps(..., allow_nan=False)` and `to_jsonable` is idempotent; the input is not mutated |
| `mask_secret` | Keep at most `visible` characters in total (half at each end), and only when `len(value) >= min_length`; otherwise return only `mask`. Never reveal more than about a quarter of the secret: at most `len(value) // 4` characters are shown, whatever `visible` says. An odd count puts the extra character at the start, where prefixes such as `sk-` identify the key. Output length is the same for every secret long enough to show its ends, so it does not reveal the secret's length. A negative `visible` or `min_length` raises `ValueError`; a non-`str` value, `None` included, raises `TypeError`. | `""`; a 1-character secret; `min_length - 1` and `min_length` (the boundary); a long API key shows only its ends; `visible=0`; `visible=1` (no end characters, so not `value[-0:]`); a large `visible` is capped |
| `redact` | Return a new structure in which the value of every key matching `keys` is replaced, at any depth, including inside lists. Keys are compared case-insensitively, with `-` and `_` treated as equal. `keys` replaces the defaults (extend with `DEFAULT_SENSITIVE_KEYS | {...}`); a bare `str` for `keys`, or a non-`str` entry, raises `TypeError`. A matching key's whole value is replaced, whatever its type, without looking inside. Mappings become new dicts, and lists and tuples are rebuilt as the same type; every other value, dataclasses included, is returned as is. To redact an object, use `redact(to_jsonable(obj))`. `DEFAULT_SENSITIVE_KEYS` is stored normalized and covers common names and HTTP headers, but because matching is exact, `db_password` or `github_token` needs to be added. | `{"Password": ...}` and `{"api-key": ...}` match; `{"tokenizer": ...}` does **not** match (exact match after normalization, no substring match); nested lists of dicts; non-string values are redacted too; the input is not mutated; containers are new even when nothing matches; non-`str` keys in the data are kept |

## Patterns this package teaches

- **Sentinel default** (`to_int`): a private `MISSING` object tells "no
  default given" apart from `default=None`.
- **`@overload`** (`to_int`): mypy sees `int` for `to_int(x)` and
  `int | None` for `to_int(x, default=None)`.
- **Recursive type aliases** (`JSONValue`): a type that refers to itself, and
  type-checking recursive code against it.
- **Type dispatch** (`to_jsonable`): either an ordered `isinstance` chain or
  `functools.singledispatch`. Keep the dispatch private: exposing a
  registration hook would make it public API.
- **Cycle detection** (`to_jsonable`): track the `id()`s of containers on the
  current path.
- **Never mutating inputs** (`deep_merge`, `redact`, `to_jsonable`): test it
  explicitly.
- **Secure defaults** (`mask_secret`, `redact`): the safe behaviour needs no
  configuration, and revealing more must be an explicit choice.
- **Round-trip testing** (`format_bytes` with `parse_bytes`).

## Out of scope

- Email and URL validation. A regex gets these wrong, and proper parsers
  belong in other libraries.
- Timezone database handling. Use `zoneinfo`.
- Anything that needs a third-party runtime dependency.
- Anything listed in decision 4.
- **Secret detection.** `redact` masks values under keys you name. It does
  not scan free text for secrets, and the docs must not suggest that it
  does.

## Roadmap

**0.2.0 candidates:**

- `atomic_write(path, data)`: write to a temp file in the same directory,
  `fsync`, then `os.replace`. This is the strongest candidate and could be
  promoted into 0.1.0 (see the open decisions).
- `safe_filename(name)`: strip path separators, `..`, control characters
  and reserved Windows names such as `CON` and `NUL`; keep the extension;
  enforce a length limit.
- `stable_hash(obj)`: a deterministic fingerprint of a JSON-like structure
  (sorted keys, normalized floats) for cache and idempotency keys. Build it
  on `to_jsonable`.
- `to_snake_case`: `"HTTPResponse"` → `"http_response"`.
- `flatten_dict`.
- `parse_duration`.

**Build order for 0.1.0.** Write each module's tests first, as
`pytest.mark.parametrize` tables.

1. `exceptions.py` and `_conversion.py`
2. `_sizes.py`
3. `_mappings.py`
4. `_text.py`
5. `_dates.py`, which fixes the datetime policy that `to_jsonable` reuses
6. `_serialization.py`
7. `_redaction.py`, which reuses the nested-traversal approach from
   `_mappings.py`

## Open decisions

1. ~~**`format_bytes` default units.**~~ **Decided: decimal** (kB, MB),
   which matches macOS Finder and disk vendors. Binary (KiB, MiB), which
   matches most Linux tools, needs `binary=True`. `tests/test_sizes.py`
   encodes this.
2. **Hypothesis:** add it as a dev-only dependency for property-based tests
   of the round trips and "never mutates"?
3. ~~**`to_jsonable` and naive datetimes.**~~ **Decided: raise**
   `ConversionError`, in line with `parse_datetime`. An ISO string with no
   offset would be friendlier for logging, but it is ambiguous, and the
   caller can attach a zone first. `tests/test_serialization.py` encodes
   this.
4. ~~**`to_jsonable` and NaN or infinity.**~~ **Decided: raise**
   `ConversionError`. `json.dumps` writes `NaN`, which is not valid JSON;
   `None` would silently change the meaning, and a string would change the
   type. `tests/test_serialization.py` encodes this.
5. **`atomic_write` in 0.1.0:** promoting it would make 14 functions.
