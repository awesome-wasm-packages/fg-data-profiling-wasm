#!/usr/bin/env bash
# Back-compat wrapper — prefer ./scripts/sync-upstream.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec "$ROOT/scripts/sync-upstream.sh" "$@"
