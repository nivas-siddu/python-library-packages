# python-library-packages

A portfolio of small, focused, independently published Python libraries.
Each one solves a single recurring engineering problem, ships with types and
tests, and is installable from PyPI on its own.

## Repository layout

```
python-library-packages/
├── pyproject.toml          # workspace root: shared ruff / mypy / pytest / coverage config
├── uv.lock                 # one lockfile for the whole workspace
├── Makefile                # every command you need (run `make`)
├── packages/               # one directory per published library
│   └── pyutils-kit/
│       ├── pyproject.toml  # its own name, version, dependencies
│       ├── README.md       # shown on PyPI
│       ├── CHANGELOG.md
│       ├── LICENSE
│       ├── src/pyutils_kit/
│       ├── tests/
│       └── examples/
├── templates/package/      # the template new packages are rendered from
├── scripts/
│   ├── new_package.py      # scaffold a package (validates name, checks PyPI)
│   └── verify_wheel.sh     # build a wheel and test it in a clean env
├── tests/                  # tests for the repo tooling itself
├── docs/                   # standards and release process
└── .github/workflows/      # CI (every package × Python 3.11–3.15) and release
```

**Why one repository instead of ten?** All ten libraries share the same
tooling, so the configuration lives in one place and improvements apply
everywhere. Every package still has its own version, changelog and PyPI
release, and CI tests each wheel in isolation, so no package can quietly
depend on a sibling. If one library outgrows the repo, split it out with
`git filter-repo --subdirectory-filter packages/<name>`.

## Quickstart

Requires [uv](https://docs.astral.sh/uv/).

```bash
make install                # create .venv with all packages + dev tools
make check                  # lint + strict types + tests with coverage (≥90%)
make verify PKG=pyutils-kit # build the wheel, test it in a clean env
```

Start a new library:

```bash
make new NAME=pybbox-kit DESC="Bounding-box conversions and geometry for computer vision."
```

## Roadmap

| #   | Package            | Focus                                  | Status                               |
| --- | ------------------ | -------------------------------------- | ------------------------------------ |
| 1   | `pyutils-kit`      | Packaging fundamentals, clean APIs     | Scaffolded                           |
| 2   | ~~`pylogkit`~~     | Logging, handlers, configuration       | **Name taken on PyPI**, so rename it |
| 3   | `pyconfig-kit`     | Validation, environment management     | Name available                       |
| 4   | ~~`pyretry`~~      | Decorators, exceptions, timing         | **Name taken on PyPI**, so rename it |
| 5   | `pybbox-kit`       | Algorithms, geometry, numerical tests  | Name available                       |
| 6   | `doc-chunker`      | Text processing, extensible interfaces | Name available                       |
| 7   | `pydata-validator` | Data validation, optional integrations | Name available                       |
| 8   | `llm-token-meter`  | Provider adapters, cost calculation    | Name available                       |
| 9   | `llm-eval-kit`     | Evaluation architecture, metrics       | Name available                       |
| 10  | `agent-trace`      | Instrumentation, event models          | Name available                       |

Name availability was checked on 2026-12-04. `make new` checks it again,
because names get claimed.

## Documentation

- [Package standards](docs/package-standards.md): what every library must meet before release
- [Releasing](docs/releasing.md): TestPyPI, then PyPI, via Trusted Publishing
- [Contributing](CONTRIBUTING.md): day-to-day workflow

## License

MIT. Each package carries its own `LICENSE` file.
