# Releasing a package

Releases are per package and run through `.github/workflows/release.yml`
using [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/).
GitHub proves its identity to PyPI over OIDC, so no API token is stored
anywhere.

## One-time setup

### GitHub environments (once per repository): done

| Environment | Who can deploy to it |
| ----------- | -------------------- |
| `testpypi` | the `main` branch only |
| `pypi` | tags matching `*-v*` only |

Both are in Settings → Environments. Because PyPI only trusts these exact
environment names, a workflow run on any other branch or tag cannot publish.

> **Recommended once the repo is public:** add yourself as a *required
> reviewer* on `pypi`, so every real release waits for a manual approval.
> GitHub's free plan doesn't offer required reviewers on private repos.

### PyPI pending publishers (once per package)

A *pending publisher* lets the first upload create the PyPI project. Add one
on **each** index while logged in:

- TestPyPI: <https://test.pypi.org/manage/account/publishing/>, with environment `testpypi`
- PyPI: <https://pypi.org/manage/account/publishing/>, with environment `pypi`

| Field | Value |
| ----- | ----- |
| PyPI Project Name | the package name, e.g. `pyutils-kit` |
| Owner | `nivas-siddu` |
| Repository name | `python-library-packages` |
| Workflow name | `release.yml` |
| Environment name | `testpypi` or `pypi` (must match exactly) |

A pending publisher does not reserve the name. Publish soon after adding it,
or someone else can register the name first.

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

## Troubleshooting

If only the publish job failed, fix the cause and then re-run just that job.
The rerun reuses the distributions that were already built and tested:

```bash
gh run rerun <run-id> --failed
```

### `invalid-publisher`: "Publisher with matching claims was not found"

TestPyPI or PyPI accepted GitHub's token but has no publisher with exactly
matching values. Lookup is an exact, case-sensitive match on owner,
repository name and workflow file name, and then on an environment that
matches or is blank. The failed job log prints the claims GitHub sent;
compare them with the publisher:

| Claim in the log | Publisher field | Must be |
| ---------------- | --------------- | ------- |
| `repository_owner` | Owner | `nivas-siddu` |
| `repository` | Repository name | `python-library-packages` (name only, not `owner/name` or a URL) |
| `job_workflow_ref` | Workflow name | `release.yml` (file name only, not the path) |
| `environment` | Environment name | `testpypi` on TestPyPI, `pypi` on PyPI |

Also check that you added it while logged in to the right service. TestPyPI
and PyPI accounts are separate. Pending publishers can't be edited, so
delete the wrong one and add it again.

The `sub` claim is ignored by PyPI. Its `owner@id/repo@id` format comes
from the repository's immutable-subject OIDC setting and is not a cause.

### 400 "Non-user identities cannot create new projects"

The publisher matched, but its **PyPI Project Name** differs from `name`
in the package's `pyproject.toml`. Re-create the pending publisher with the
package's exact distribution name, for example `pyutils-kit`.

## Manual fallback (first-time learning only)

```bash
make build PKG=<pkg>
uv run twine check --strict dist/<pkg>/*
uv run twine upload --repository testpypi dist/<pkg>/*
```

This uses an API token in `~/.pypirc`. Prefer Trusted Publishing for
anything you maintain.
