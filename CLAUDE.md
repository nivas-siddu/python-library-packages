# python-library-packages

A uv-workspace monorepo of small, independently published PyPI libraries. It
is a learning portfolio: Nivas writes the library logic to learn library
design. Help with design, review and tooling, and don't implement package
features unless asked.

## Structure

- `packages/<dist-name>/`: one library each (src layout, own pyproject,
  version, CHANGELOG, LICENSE). Import name = dist name with `-` → `_`.
- Root `pyproject.toml`: shared ruff/mypy/pytest/coverage config and
  `[tool.scaffold]` values. Do not add `[tool.ruff]` to package pyprojects,
  or ruff stops inheriting the root config.
- `templates/package/`: rendered by `scripts/new_package.py` (`{{placeholders}}`).
  It is not valid Python and is excluded from ruff.
- `tests/`: tests for the repo tooling (`scripts/`).

## Commands

```bash
make install                      # uv sync --all-packages
make check                        # ruff + mypy --strict + pytest (coverage ≥ 90%)
make verify PKG=<name> [PY=3.11]  # build wheel, test it in an isolated env
make new NAME=<name> DESC="..."   # scaffold a package
```

## Conventions

- Python ≥ 3.11 (3.10 reached EOL in Oct 2026). CI matrix: 3.11–3.15.
- Zero runtime deps by default; heavy deps go in optional extras.
- Each package has one base exception (`<Pkg>Error`). Bad input *data* raises a subclass of it
  (also inheriting `ValueError` etc. where it fits); API *misuse* raises built-in `ValueError`/`TypeError`.
  See docs/package-standards.md.
- Library code uses `logging.getLogger(__name__)`, never `print`, and never configures handlers.
- Packages must not import siblings unless they declare the dependency
  (`verify_wheel.sh` catches this).
- Release tags: `<dist-name>-v<version>`. See `docs/releasing.md`.
