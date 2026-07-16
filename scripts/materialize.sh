#!/usr/bin/env bash
# Pull upstream fg-data-profiling and apply Pyodide patches into this repo.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM_URL="${UPSTREAM_URL:-https://github.com/Data-Centric-AI-Community/fg-data-profiling.git}"
UPSTREAM_REF="${UPSTREAM_REF:-develop}"
WORK="${TMPDIR:-/tmp}/fg-data-profiling-upstream-$$"

cleanup() { rm -rf "$WORK"; }
trap cleanup EXIT

echo "==> Cloning ${UPSTREAM_URL}@${UPSTREAM_REF}"
git clone --depth 1 --branch "$UPSTREAM_REF" "$UPSTREAM_URL" "$WORK"

echo "==> Syncing source tree"
mkdir -p "$ROOT/src"
rsync -a --delete \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  "$WORK/src/" "$ROOT/src/"

# Keep packaging files we own; only borrow templates/manifest helpers if missing
if [[ ! -f "$ROOT/MANIFEST.in" ]]; then
  cp "$WORK/MANIFEST.in" "$ROOT/MANIFEST.in"
fi

echo "==> Applying Pyodide patches"
git -C "$ROOT" apply --whitespace=fix "$ROOT/patches/0001-pyodide-friendly-defaults.patch"

# Ensure version module exists for imports before setup.py runs
VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
mkdir -p "$ROOT/src/data_profiling"
printf "__version__ = '%s'\n" "$VERSION" > "$ROOT/src/data_profiling/version.py"

# Drop spark backend from default installs? Keep sources; import is already gated on pyspark.
echo "==> Materialized upstream into src/ (version ${VERSION})"
echo "    Next: python -m build  # or use examples/pyodide_install.py in the browser"
