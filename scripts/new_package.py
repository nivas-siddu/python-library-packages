"""Scaffold a new library under packages/ from templates/package/.

Usage:
    uv run python scripts/new_package.py pyutils-kit \
        --description "Small, dependency-free utilities for everyday Python."

The script validates the distribution name, refuses names that shadow a
standard-library module or are already registered on PyPI, renders the
template, and prints the next steps. Author and repository URL come from
``[tool.scaffold]`` in the workspace ``pyproject.toml``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import re
import shutil
import sys
import tomllib
import urllib.error
import urllib.request
from enum import Enum
from pathlib import Path

logger = logging.getLogger("new_package")

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = ROOT / "templates" / "package"
PACKAGES_DIR = ROOT / "packages"
IMPORT_NAME_PLACEHOLDER = "__import_name__"

_NAME_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
_PLACEHOLDER_RE = re.compile(r"\{\{([a-z_]+)\}\}")
_PYPI_URL = "https://pypi.org/pypi/{name}/json"


class ScaffoldError(Exception):
    """Raised when a package cannot be scaffolded."""


class PypiStatus(Enum):
    """Result of looking a name up on PyPI."""

    AVAILABLE = "available"
    TAKEN = "taken"
    UNKNOWN = "unknown"


def validate_dist_name(name: str) -> str:
    """Validate a distribution name and return its import name.

    Args:
        name: Proposed PyPI distribution name, e.g. ``pybbox-kit``.

    Returns:
        The matching import name, e.g. ``pybbox_kit``.

    Raises:
        ScaffoldError: If the name is malformed or shadows a stdlib module.
    """
    if not _NAME_RE.fullmatch(name):
        raise ScaffoldError(
            f"invalid name {name!r}: use lowercase letters, digits and single "
            "hyphens, starting with a letter (e.g. 'pybbox-kit')"
        )
    import_name = name.replace("-", "_")
    if import_name in sys.stdlib_module_names:
        raise ScaffoldError(
            f"import name {import_name!r} shadows a standard-library module"
        )
    return import_name


def error_class_name(import_name: str) -> str:
    """Derive the base exception class name: ``pybbox_kit`` -> ``PybboxKitError``."""
    return "".join(part.capitalize() for part in import_name.split("_")) + "Error"


def check_pypi(name: str, timeout: float = 5.0) -> PypiStatus:
    """Look up a distribution name on PyPI.

    A 404 means no project is registered under that exact (normalized) name.
    PyPI can still reject names that are confusingly similar to existing
    ones, so ``AVAILABLE`` is a strong hint, not a guarantee.
    """
    url = _PYPI_URL.format(name=name)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            json.load(response)
            return PypiStatus.TAKEN
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return PypiStatus.AVAILABLE
        logger.warning("PyPI returned HTTP %s for %s", exc.code, name)
    except (urllib.error.URLError, TimeoutError) as exc:
        logger.warning("could not reach PyPI to check %s: %s", name, exc)
    return PypiStatus.UNKNOWN


def load_scaffold_config(pyproject: Path) -> dict[str, str]:
    """Read ``[tool.scaffold]`` from the workspace pyproject.toml."""
    with pyproject.open("rb") as fh:
        data = tomllib.load(fh)
    config = data.get("tool", {}).get("scaffold", {})
    missing = {"author", "repo_url"} - config.keys()
    if missing:
        raise ScaffoldError(f"[tool.scaffold] is missing keys: {sorted(missing)}")
    return {"author": str(config["author"]), "repo_url": str(config["repo_url"])}


def build_context(
    dist_name: str,
    description: str,
    author: str,
    repo_url: str,
    year: int,
) -> dict[str, str]:
    """Build the placeholder values used to render the template."""
    import_name = validate_dist_name(dist_name)
    return {
        "dist_name": dist_name,
        "import_name": import_name,
        "error_class": error_class_name(import_name),
        "description": description,
        "author": author,
        "repo_url": repo_url.rstrip("/"),
        "year": str(year),
    }


def _render_text(text: str, context: dict[str, str], source: Path) -> str:
    def substitute(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in context:
            raise ScaffoldError(f"unknown placeholder {{{{{key}}}}} in {source}")
        return context[key]

    return _PLACEHOLDER_RE.sub(substitute, text)


def render_template(
    template_dir: Path, target_dir: Path, context: dict[str, str]
) -> list[Path]:
    """Copy ``template_dir`` to ``target_dir``, filling in placeholders.

    Placeholders look like ``{{name}}`` in file contents; a path segment named
    ``__import_name__`` is renamed to the package's import name.

    Returns:
        The files written, relative to ``target_dir``.

    Raises:
        ScaffoldError: If ``target_dir`` exists or a placeholder is unknown.
    """
    if target_dir.exists():
        raise ScaffoldError(f"{target_dir} already exists")

    written: list[Path] = []
    staging = target_dir.with_name(f".{target_dir.name}.tmp")
    shutil.rmtree(staging, ignore_errors=True)
    try:
        for source in sorted(template_dir.rglob("*")):
            if not source.is_file() or "__pycache__" in source.parts:
                continue
            relative = Path(
                *(
                    context["import_name"] if part == IMPORT_NAME_PLACEHOLDER else part
                    for part in source.relative_to(template_dir).parts
                )
            )
            destination = staging / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            text = source.read_text(encoding="utf-8")
            destination.write_text(
                _render_text(text, context, source), encoding="utf-8"
            )
            written.append(relative)
        staging.rename(target_dir)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return written


def _display(path: Path) -> str:
    """Show ``path`` relative to the repo root when possible."""
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", help="PyPI distribution name, e.g. pybbox-kit")
    parser.add_argument("--description", required=True, help="one-line package summary")
    parser.add_argument(
        "--skip-pypi-check",
        action="store_true",
        help="do not check name availability on PyPI (offline use)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args(argv)

    try:
        config = load_scaffold_config(ROOT / "pyproject.toml")
        context = build_context(
            dist_name=args.name,
            description=args.description,
            author=config["author"],
            repo_url=config["repo_url"],
            year=dt.date.today().year,
        )
        if not args.skip_pypi_check:
            status = check_pypi(args.name)
            if status is PypiStatus.TAKEN:
                raise ScaffoldError(
                    f"{args.name!r} is already registered on PyPI; pick another name"
                )
            logger.info("PyPI name check for %s: %s", args.name, status.value)
        target = PACKAGES_DIR / args.name
        files = render_template(TEMPLATE_DIR, target, context)
    except ScaffoldError as exc:
        logger.error("%s", exc)
        return 1

    if "YOUR_GITHUB_USERNAME" in context["repo_url"]:
        logger.warning(
            "repo_url is still a placeholder; set [tool.scaffold].repo_url in "
            "pyproject.toml and update %s/pyproject.toml",
            _display(target),
        )
    logger.info("created %s (%d files)", _display(target), len(files))
    logger.info("next: uv sync && make verify PKG=%s", args.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
