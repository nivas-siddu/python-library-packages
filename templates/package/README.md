# {{dist_name}}

{{description}}

## Installation

```bash
pip install {{dist_name}}
```

## Quickstart

```python
import {{import_name}}

print({{import_name}}.__version__)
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
| `{{error_class}}` | Base class for every error this library raises. |

## Development

This package lives in a monorepo. From the repository root:

```bash
make install                       # set up the workspace
make test                          # run all tests with coverage
make verify PKG={{dist_name}}      # build the wheel and test it in a clean env
```

## License

MIT
