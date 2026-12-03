# Releasing a package

Releases are per package and run through `.github/workflows/release.yml`
using [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/).
GitHub proves its identity to PyPI over OIDC, so no API token is stored
anywhere.

## One-time setup (per package)

1. **GitHub environments:** in repo Settings → Environments, create
   `testpypi` and `pypi`. Add yourself as a required reviewer on `pypi`, so
   a real release always needs a manual click.
2. **TestPyPI:** at <https://test.pypi.org/manage/account/publishing/>, add a
   *pending publisher*:
   - PyPI project name: the package name, e.g. `pyutils-kit`
   - Owner / repository: your GitHub user and `python-library-packages`
   - Workflow name: `release.yml`
   - Environment: `testpypi`
3. **PyPI:** do the same at <https://pypi.org/manage/account/publishing/>
   with environment `pypi`.

TestPyPI and PyPI are separate services with separate accounts.

## Every release

```bash
# 1. Bump the version in packages/<pkg>/pyproject.toml and update CHANGELOG.md
# 2. Check everything locally
make check
make verify PKG=<pkg>

# 3. Commit and push to main, then wait for CI to pass

# 4. Dry run on TestPyPI: GitHub → Actions → Release → Run workflow → <pkg>
#    Then install it in a clean env:
uv run --isolated --no-project \
    --index https://test.pypi.org/simple/ --index-strategy unsafe-best-match \
    --with <pkg> -- python -c "import <import_name>; print(<import_name>.__version__)"

# 5. Real release: tag format is <pkg>-v<version>
git tag pyutils-kit-v0.1.0
git push origin pyutils-kit-v0.1.0
```

The workflow refuses to publish if the tag version does not match
`pyproject.toml`, or if the wheel fails its clean-environment tests.

> TestPyPI does not allow re-uploading the same version. To repeat a dry run,
> bump to a pre-release such as `0.1.0rc1`.

## Manual fallback (first-time learning only)

```bash
make build PKG=<pkg>
uv run twine check --strict dist/<pkg>/*
uv run twine upload --repository testpypi dist/<pkg>/*
```

This uses an API token in `~/.pypirc`. Prefer Trusted Publishing for
anything you maintain.
