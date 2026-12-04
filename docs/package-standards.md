# Package standards

Every library in `packages/` must meet these before any release. The template
and CI enforce the first block automatically; the second needs a human.

## Enforced by tooling

| Standard | Enforced by |
| -------- | ----------- |
| `src/` layout, `py.typed` marker | `templates/package/` |
| Lint and format clean | `ruff` in CI |
| Public functions documented (Google style) | `ruff` `D` rules |
| Fully typed, strict (tests included) | `mypy --strict` via `make typecheck` in CI |
| ≥ 90% line + branch coverage | `pytest-cov` `fail_under` |
| Works from the built wheel, not just from source | `scripts/verify_wheel.sh` |
| No undeclared dependencies (incl. sibling packages) | wheel tested in an isolated env |
| Supports Python 3.11–3.15 | CI matrix |
| Valid PyPI metadata | `twine check --strict` |
| Name does not shadow stdlib, not taken on PyPI | `scripts/new_package.py` |

## Needs a human (release checklist)

- [ ] **Scope:** the README's "Does / Deliberately does not" section is filled in
- [ ] **Public API:** everything users need is importable from the top-level package and listed in `__all__`; everything else is `_private`
- [ ] **Errors:** bad *data* raises a subclass of the package's base error; programmer *misuse* (invalid arguments) raises built-in `ValueError`/`TypeError`; every message says what to fix
- [ ] **Inputs:** invalid inputs fail fast with a clear error, never with a silent wrong answer
- [ ] **Tests:** normal cases, edge cases (empty, zero, boundary, unicode), invalid input, failure paths
- [ ] **Dependencies:** core has zero (or justified) runtime dependencies; heavy ones are `optional-dependencies` extras
- [ ] **Docs:** README quickstart runs as written; `examples/` scripts run
- [ ] **Versioning:** version bumped per SemVer; `CHANGELOG.md` updated, `[Unreleased]` moved under the new version
- [ ] **Hygiene:** no secrets, private data or proprietary code; `repo_url` placeholder replaced
- [ ] **TestPyPI:** published there and installed in a clean env before the real PyPI release

## Design rules

- **Two kinds of error.** Errors caused by the *data* a caller passes in
  (an unparseable string, a malformed file) raise a subclass of the
  package's base error. Where a built-in error fits, the subclass inherits
  from it too, so `except ValueError` keeps working: for example,
  `class ConversionError(PyutilsKitError, ValueError)`. Errors caused by
  *misusing the API* (a negative `max_length`, the wrong argument type)
  raise plain `ValueError` or `TypeError`, as the standard library does.
  Those are bugs to fix, not conditions to handle, so callers should not
  need to catch them.
- **One problem per package.** If a module would be unrelated to the
  package's one-line description, it belongs in another package.
- **Library code never prints and never configures logging.** Use
  `logging.getLogger(__name__)` and let the application decide handlers.
- **Don't name modules after stdlib modules.** For example, use
  `collection_utils.py`, not `collections.py`. Shadowing breaks imports in
  confusing ways.
- **Semantic versioning:** `0.x` while the API is still settling. `1.0.0`
  is a promise. After 1.0, any breaking change is a major bump.
- **Deprecate before removing:** emit a `DeprecationWarning` for at least one
  minor release before deleting public API.
