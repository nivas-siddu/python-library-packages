"""Tests for the package scaffolding script."""

import io
import re
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path

import pytest

import new_package
from new_package import (
    TEMPLATE_DIR,
    PypiStatus,
    ScaffoldError,
    build_context,
    check_pypi,
    error_class_name,
    find_similar_on_pypi,
    load_scaffold_config,
    render_template,
    separator_variants,
    validate_dist_name,
)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("pybbox-kit", "pybbox_kit"),
        ("doc-chunker", "doc_chunker"),
        ("llm-eval-kit2", "llm_eval_kit2"),
        ("simple", "simple"),
    ],
)
def test_validate_dist_name_accepts_valid_names(name: str, expected: str) -> None:
    assert validate_dist_name(name) == expected


@pytest.mark.parametrize(
    "name",
    ["", "PyBBox", "1kit", "-kit", "kit-", "my--kit", "my_kit", "my.kit", "a b"],
)
def test_validate_dist_name_rejects_malformed_names(name: str) -> None:
    with pytest.raises(ScaffoldError, match="invalid name"):
        validate_dist_name(name)


@pytest.mark.parametrize("name", ["json", "logging", "collections"])
def test_validate_dist_name_rejects_stdlib_shadowing(name: str) -> None:
    with pytest.raises(ScaffoldError, match="shadows"):
        validate_dist_name(name)


def test_error_class_name() -> None:
    assert error_class_name("pybbox_kit") == "PybboxKitError"
    assert error_class_name("doc_chunker") == "DocChunkerError"


def _context() -> dict[str, str]:
    return build_context(
        dist_name="demo-kit",
        description="A demo package.",
        author="Test Author",
        repo_url="https://github.com/example/repo/",
        year=2026,
    )


def test_render_template_produces_complete_package(tmp_path: Path) -> None:
    target = tmp_path / "demo-kit"
    written = render_template(TEMPLATE_DIR, target, _context())

    expected = {
        Path("pyproject.toml"),
        Path("README.md"),
        Path("CHANGELOG.md"),
        Path("LICENSE"),
        Path("src/demo_kit/__init__.py"),
        Path("src/demo_kit/exceptions.py"),
        Path("src/demo_kit/py.typed"),
        Path("tests/test_public_api.py"),
    }
    assert expected <= set(written)

    leftover = re.compile(r"\{\{[a-z_]+\}\}|__import_name__")
    for relative in written:
        text = (target / relative).read_text(encoding="utf-8")
        assert not leftover.search(text), f"unrendered placeholder in {relative}"

    pyproject = (target / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "demo-kit"' in pyproject
    assert "https://github.com/example/repo/issues" in pyproject  # trailing / stripped
    assert "class DemoKitError(Exception)" in (
        target / "src/demo_kit/exceptions.py"
    ).read_text(encoding="utf-8")


def test_render_template_refuses_existing_target(tmp_path: Path) -> None:
    target = tmp_path / "demo-kit"
    target.mkdir()
    with pytest.raises(ScaffoldError, match="already exists"):
        render_template(TEMPLATE_DIR, target, _context())


def test_render_template_rejects_unknown_placeholder_and_cleans_up(
    tmp_path: Path,
) -> None:
    template = tmp_path / "template"
    template.mkdir()
    (template / "file.txt").write_text("{{nope}}", encoding="utf-8")
    target = tmp_path / "out"

    with pytest.raises(ScaffoldError, match="unknown placeholder"):
        render_template(template, target, _context())
    assert not target.exists()
    assert not (tmp_path / ".out.tmp").exists()


def test_main_refuses_name_taken_on_pypi(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(new_package, "PACKAGES_DIR", tmp_path)
    monkeypatch.setattr(new_package, "check_pypi", lambda name: PypiStatus.TAKEN)

    exit_code = new_package.main(["demo-kit", "--description", "x"])

    assert exit_code == 1
    assert not (tmp_path / "demo-kit").exists()


def test_main_creates_package_offline(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(new_package, "PACKAGES_DIR", tmp_path)

    def fail_if_called(name: str) -> PypiStatus:
        raise AssertionError("PyPI must not be contacted with --skip-pypi-check")

    monkeypatch.setattr(new_package, "check_pypi", fail_if_called)

    exit_code = new_package.main(
        ["demo-kit", "--description", "x", "--skip-pypi-check"]
    )

    assert exit_code == 0
    assert (tmp_path / "demo-kit" / "src" / "demo_kit" / "__init__.py").is_file()


class _FakeResponse(io.BytesIO):
    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://pypi.org", code, "err", Message(), None)


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        (_FakeResponse(b'{"info": {}}'), PypiStatus.TAKEN),
        (_http_error(404), PypiStatus.AVAILABLE),
        (_http_error(503), PypiStatus.UNKNOWN),
        (urllib.error.URLError("offline"), PypiStatus.UNKNOWN),
        (TimeoutError(), PypiStatus.UNKNOWN),
    ],
)
def test_check_pypi_maps_responses(
    monkeypatch: pytest.MonkeyPatch, outcome: object, expected: PypiStatus
) -> None:
    def fake_urlopen(url: str, timeout: float) -> object:
        assert url == "https://pypi.org/pypi/demo-kit/json"
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert check_pypi("demo-kit") is expected


def test_load_scaffold_config_reads_values(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[tool.scaffold]\nauthor = "A"\nrepo_url = "https://x"\n', encoding="utf-8"
    )
    assert load_scaffold_config(pyproject) == {"author": "A", "repo_url": "https://x"}


def test_load_scaffold_config_reports_missing_keys(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[tool.scaffold]\nauthor = "A"\n', encoding="utf-8")
    with pytest.raises(ScaffoldError, match="repo_url"):
        load_scaffold_config(pyproject)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("pykit", []),
        ("py-kit", ["pykit"]),
        ("py-kit-box", ["py-kitbox", "pykit-box", "pykitbox"]),
        ("a-b-c-d-e-f", ["abcdef"]),
    ],
)
def test_separator_variants(name: str, expected: list[str]) -> None:
    assert separator_variants(name) == expected


def test_find_similar_on_pypi_returns_only_taken_variants(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probed: list[str] = []

    def fake_check(name: str) -> PypiStatus:
        probed.append(name)
        return PypiStatus.TAKEN if name == "pykitbox" else PypiStatus.AVAILABLE

    monkeypatch.setattr(new_package, "check_pypi", fake_check)

    assert find_similar_on_pypi("py-kit-box") == ["pykitbox"]
    assert probed == ["py-kitbox", "pykit-box", "pykitbox"]


def _fake_pypi(taken: set[str], seen: list[str]) -> object:
    def fake_check(name: str) -> PypiStatus:
        seen.append(name)
        return PypiStatus.TAKEN if name in taken else PypiStatus.AVAILABLE

    return fake_check


def test_main_refuses_name_too_similar_to_existing_project(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(new_package, "PACKAGES_DIR", tmp_path)
    monkeypatch.setattr(new_package, "check_pypi", _fake_pypi({"demokit"}, []))

    exit_code = new_package.main(["demo-kit", "--description", "x"])

    assert exit_code == 1
    assert not (tmp_path / "demo-kit").exists()
    assert "too similar to demokit" in caplog.text


def test_main_creates_package_when_no_similar_name_exists(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[str] = []
    monkeypatch.setattr(new_package, "PACKAGES_DIR", tmp_path)
    monkeypatch.setattr(new_package, "check_pypi", _fake_pypi(set(), seen))

    exit_code = new_package.main(["demo-kit", "--description", "x"])

    assert exit_code == 0
    assert seen == ["demo-kit", "demokit"]
    assert (tmp_path / "demo-kit").is_dir()


def test_main_skips_similarity_probe_when_pypi_unreachable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[str] = []

    def unreachable(name: str) -> PypiStatus:
        seen.append(name)
        return PypiStatus.UNKNOWN

    monkeypatch.setattr(new_package, "PACKAGES_DIR", tmp_path)
    monkeypatch.setattr(new_package, "check_pypi", unreachable)

    exit_code = new_package.main(["demo-kit", "--description", "x"])

    assert exit_code == 0
    assert seen == ["demo-kit"]
