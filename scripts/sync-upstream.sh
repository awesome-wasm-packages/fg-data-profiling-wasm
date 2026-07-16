#!/usr/bin/env bash
# Sync vendored src/ from upstream fg-data-profiling and re-apply Pyodide patches.
#
# Usage:
#   ./scripts/sync-upstream.sh                  # sync to ref in upstream.lock.json
#   ./scripts/sync-upstream.sh --ref develop
#   ./scripts/sync-upstream.sh --ref v4.9.0
#   ./scripts/sync-upstream.sh --check          # exit 1 if upstream moved
#   ./scripts/sync-upstream.sh --regen-patches  # rewrite patches/ from current src vs clean upstream
#   ./scripts/sync-upstream.sh --bump patch     # after sync, bump VERSION (patch|minor|major)
#
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOCK="$ROOT/upstream.lock.json"
PATCH_DIR="$ROOT/patches"
DEFAULT_URL="https://github.com/Data-Centric-AI-Community/fg-data-profiling.git"
WORK_DIR=""

MODE="sync"
REF=""
BUMP=""
URL=""

die() { echo "error: $*" >&2; exit 1; }

cleanup_work() {
  if [[ -n "${WORK_DIR}" && -d "${WORK_DIR}" ]]; then
    rm -rf "${WORK_DIR}"
  fi
}
trap cleanup_work EXIT

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) MODE="check"; shift ;;
    --regen-patches) MODE="regen"; shift ;;
    --ref) REF="${2:-}"; shift 2 ;;
    --url) URL="${2:-}"; shift 2 ;;
    --bump) BUMP="${2:-}"; shift 2 ;;
    -h|--help)
      sed -n '2,14p' "$0"
      exit 0
      ;;
    *) die "unknown arg: $1" ;;
  esac
done

if [[ ! -f "$LOCK" ]]; then
  die "missing $LOCK"
fi

lock_get() {
  python3 - "$LOCK" "$1" <<'PY'
import json, sys
lock = json.load(open(sys.argv[1]))
print(lock.get(sys.argv[2], "") or "")
PY
}

lock_url="$(lock_get url)"
lock_ref="$(lock_get ref)"
lock_commit="$(lock_get commit)"

URL="${URL:-${lock_url:-$DEFAULT_URL}}"
REF="${REF:-${lock_ref:-develop}}"

remote_sha() {
  # Resolve ref → commit (branch, tag, or full SHA)
  local ref="$1"
  if [[ "$ref" =~ ^[0-9a-f]{40}$ ]]; then
    echo "$ref"
    return
  fi
  local line
  line="$(git ls-remote "$URL" "refs/heads/${ref}" "refs/tags/${ref}" "refs/tags/${ref}^{}" | head -n 1 || true)"
  if [[ -z "$line" ]]; then
    # try bare ref
    line="$(git ls-remote "$URL" "$ref" | head -n 1 || true)"
  fi
  [[ -n "$line" ]] || die "could not resolve ref '$ref' on $URL"
  # Prefer peeled annotated tag (second field from ^{} lines already filtered by ls-remote order)
  # Take first SHA column
  awk '{print $1; exit}' <<<"$line"
}

write_lock() {
  local ref="$1" commit="$2"
  python3 - "$LOCK" "$URL" "$ref" "$commit" <<'PY'
import json, sys
from datetime import datetime, timezone
path, url, ref, commit = sys.argv[1:5]
lock = {
    "url": url,
    "ref": ref,
    "commit": commit,
    "synced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
}
json.dump(lock, open(path, "w"), indent=2)
open(path, "a").write("\n")
print(f"updated {path}: {ref}@{commit[:12]}")
PY
}

bump_version() {
  local kind="$1"
  python3 - "$ROOT/VERSION" "$ROOT/pyproject.toml" "$ROOT/src/data_profiling/version.py" "$kind" <<'PY'
import re, sys
from pathlib import Path
version_file, pyproject, version_py, kind = sys.argv[1:5]
text = Path(version_file).read_text().strip()
m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:([ab]|rc)(\d+))?", text)
if not m:
    raise SystemExit(f"unsupported VERSION format: {text!r}")
major, minor, patch = map(int, m.groups()[:3])
if kind == "major":
    major, minor, patch = major + 1, 0, 0
elif kind == "minor":
    minor, patch = minor + 1, 0
elif kind == "patch":
    patch += 1
else:
    raise SystemExit(f"unknown bump kind: {kind}")
new = f"{major}.{minor}.{patch}"
Path(version_file).write_text(new + "\n")
pp = Path(pyproject).read_text()
pp2, n = re.subn(r'(?m)^version = "[^"]+"', f'version = "{new}"', pp, count=1)
if n != 1:
    raise SystemExit("failed to update pyproject.toml version")
Path(pyproject).write_text(pp2)
Path(version_py).parent.mkdir(parents=True, exist_ok=True)
Path(version_py).write_text(f"__version__ = '{new}'\n")
print(f"bumped version {text} → {new}")
PY
}

clone_upstream() {
  local commit="$1" dest="$2"
  rm -rf "$dest"
  mkdir -p "$dest"
  git clone --quiet --filter=blob:none --no-checkout "$URL" "$dest"
  git -C "$dest" fetch --quiet --depth 1 origin "$commit"
  git -C "$dest" checkout --quiet "$commit"
}

apply_patches() {
  local target="$1"
  local patch
  shopt -s nullglob
  local patches=("$PATCH_DIR"/*.patch)
  [[ ${#patches[@]} -gt 0 ]] || die "no patches in $PATCH_DIR"
  for patch in "${patches[@]}"; do
    echo "    apply $(basename "$patch")"
    if ! git -C "$target" apply --whitespace=fix "$patch"; then
      echo "error: patch failed: $patch" >&2
      echo "hint: fix conflicts in src/, then run: ./scripts/sync-upstream.sh --regen-patches" >&2
      return 1
    fi
  done
}

sync_deps() {
  # Refresh dependency pins from upstream pyproject, dropping WASM blockers.
  python3 "$ROOT/scripts/_sync_deps.py" "$1/pyproject.toml" "$ROOT/pyproject.toml"
}

write_version_py() {
  local ver
  ver="$(tr -d '[:space:]' < "$ROOT/VERSION")"
  mkdir -p "$ROOT/src/data_profiling"
  printf "__version__ = '%s'\n" "$ver" > "$ROOT/src/data_profiling/version.py"
}

do_check() {
  local current remote
  current="$lock_commit"
  remote="$(remote_sha "$REF")"
  echo "lock:   ${current:-<empty>}  (ref=$REF)"
  echo "remote: $remote"
  if [[ "$current" == "$remote" ]]; then
    echo "upstream is up to date"
    exit 0
  fi
  echo "upstream has new commits"
  echo "run: ./scripts/sync-upstream.sh --ref $REF"
  exit 1
}

do_regen() {
  local commit
  commit="${lock_commit:-$(remote_sha "$REF")}"
  WORK_DIR="${TMPDIR:-/tmp}/fg-regen-$$"

  echo "==> Regenerating patches against $commit"
  clone_upstream "$commit" "$WORK_DIR"

  python3 - "$WORK_DIR" "$ROOT" "$PATCH_DIR/0001-pyodide-friendly-defaults.patch" <<'PY'
import pathlib, subprocess, sys, textwrap

clean_root = pathlib.Path(sys.argv[1])
ours_root = pathlib.Path(sys.argv[2])
out_patch = pathlib.Path(sys.argv[3])

files = [
    "src/data_profiling/config.py",
    "src/data_profiling/config_default.yaml",
    "src/data_profiling/config_minimal.yaml",
    "src/data_profiling/profile_report.py",
]

chunks = []
for rel in files:
    a = clean_root / rel
    b = ours_root / rel
    if not a.exists() or not b.exists():
        raise SystemExit(f"missing file for patch regen: {rel}")
    proc = subprocess.run(
        ["diff", "-u", str(a), str(b)],
        capture_output=True,
        text=True,
    )
    # diff returns 1 when files differ
    if proc.returncode not in (0, 1):
        raise SystemExit(proc.stderr or f"diff failed for {rel}")
    if proc.returncode == 0:
        continue
    body = proc.stdout
    # Rewrite paths to repo-relative for git apply
    body = body.replace(f"--- {a}", f"--- a/{rel}")
    body = body.replace(f"+++ {b}", f"+++ b/{rel}")
    chunks.append(body)

if not chunks:
    raise SystemExit("no differences found; nothing to regen")

header = textwrap.dedent("""\
    From: awesome-wasm-packages <noreply@local>
    Subject: [PATCH] Make fg-data-profiling Pyodide-friendly

    - Default minify_html to False (skip Rust minify-html)
    - Soft-fail minify when the extension is missing
    - Keep phi_k / numba as soft deps (already soft-imported)

    ---
""")
out_patch.write_text(header + "\n".join(chunks))
print(f"wrote {out_patch}")
PY

  write_lock "$REF" "$commit"
  echo "==> Patches regenerated"
}

do_sync() {
  local commit
  commit="$(remote_sha "$REF")"
  WORK_DIR="${TMPDIR:-/tmp}/fg-sync-$$"

  echo "==> Syncing ${URL}@${REF} ($commit)"
  clone_upstream "$commit" "$WORK_DIR"

  echo "==> Refreshing src/ from upstream"
  mkdir -p "$ROOT/src"
  rsync -a --delete \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude 'data_profiling/version.py' \
    "$WORK_DIR/src/" "$ROOT/src/"

  echo "==> Applying patches"
  apply_patches "$ROOT"

  echo "==> Syncing dependency pins from upstream pyproject.toml"
  sync_deps "$WORK_DIR"

  write_version_py
  write_lock "$REF" "$commit"

  if [[ -n "$BUMP" ]]; then
    bump_version "$BUMP"
  fi

  echo "==> Sync complete"
  echo "    upstream: $REF@$commit"
  echo "    next:"
  echo "      git diff"
  echo "      python -m build"
  echo "      # optional: ./scripts/sync-upstream.sh --bump patch"
}

case "$MODE" in
  check) do_check ;;
  regen) do_regen ;;
  sync) do_sync ;;
  *) die "unknown mode $MODE" ;;
esac
