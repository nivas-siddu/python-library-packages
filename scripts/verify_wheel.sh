#!/usr/bin/env bash
# Build one package and run its test suite against the *installed wheel* in a
# throwaway environment that contains nothing else from the workspace.
#
# This catches what testing from source cannot: files missing from the wheel,
# undeclared dependencies (including on sibling packages), and broken
# metadata.
#
# Usage: scripts/verify_wheel.sh <package-name> [python-version]
set -euo pipefail

pkg="${1:?usage: verify_wheel.sh <package-name> [python-version]}"
python_version="${2:-3.12}"

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
pkg_dir="$root/packages/$pkg"

if [[ ! "$pkg" =~ ^[a-z][a-z0-9-]*$ || ! -f "$pkg_dir/pyproject.toml" ]]; then
    echo "error: no package named '$pkg' in packages/" >&2
    exit 1
fi

out_dir="$(mktemp -d)"
trap 'rm -rf "$out_dir"' EXIT

echo "==> building $pkg"
uv build --package "$pkg" --out-dir "$out_dir" --quiet

echo "==> checking distribution metadata"
uvx --quiet twine check --strict "$out_dir"/*

wheel="$(ls "$out_dir"/*.whl)"
echo "==> testing $(basename "$wheel") on Python $python_version"
cd "$root"
uv run --isolated --no-project --quiet \
    --python "$python_version" \
    --with "$wheel" \
    --with pytest \
    -- python -m pytest "packages/$pkg/tests" -p no:cacheprovider -q
