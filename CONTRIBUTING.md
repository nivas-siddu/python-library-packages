# Contributing

## Setup

```bash
make install   # requires uv
```

## Workflow

1. Branch from `main`.
2. Write the test first, or alongside the code. Tests live next to the
   package: `packages/<pkg>/tests/`.
3. Run `make format` and then `make check` until both are clean.
4. Run `make verify PKG=<pkg>` to make sure the built wheel works on its own.
5. Add a line under `## [Unreleased]` in the package's `CHANGELOG.md`.
6. Open a pull request. CI runs lint, strict mypy, tests with coverage, and
   per-package wheel tests on Python 3.11–3.15.

## Adding a runtime dependency

Avoid it if you can. If you can't, add it to that package only:

```bash
uv add --package <pkg> <dependency>
uv add --package <pkg> --optional numpy numpy   # preferred for heavy deps
```

In the PR, explain why the standard library isn't enough.

## Commit messages

Use a short imperative subject with a scope:
`pyutils-kit: add safe_int conversion`.
