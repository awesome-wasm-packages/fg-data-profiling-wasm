# CLAUDE.md

Guidance for AI agents working in this repository.

## What this repo is

A Pyodide-friendly fork of `fg-data-profiling` (ydata-profiling). `src/` is a
**vendored copy of upstream plus a patch series** — it is not independently
maintained source.

## The one rule that matters: src/ changes must be captured in patches/

`./scripts/sync-upstream.sh` refreshes `src/` by **deleting it** (rsync
`--delete` from a clean upstream checkout) and re-applying every
`patches/*.patch` in order. Any edit to `src/` that is not represented in the
patch series is silently lost on the next sync.

After changing anything under `src/`:

1. If the change touches files not yet covered by a patch, add them to the
   appropriate file list in `scripts/_regen_patches.py`
   (`MINIFY_FILES` / `PYODIDE_FIX_FILES` for 0001, `PANDAS3_MODIFIED` /
   `PANDAS3_ADDED` for 0002, `DISPLAY_MODIFIED` for 0003,
   `FONT_SCALE_FILES` for 0004, or add a new `000N` stage for an
   unrelated feature).
2. Run `./scripts/sync-upstream.sh --regen-patches` (clones upstream at the
   commit in `upstream.lock.json`).
3. Verify the round trip: applying `patches/*.patch` in order to a clean
   upstream checkout must reproduce `src/` **byte-for-byte** (excluding
   `version.py`, `__pycache__`, `*.egg-info`).

## Patch series

| Patch | Contents |
|---|---|
| `0001-pyodide-friendly-defaults.patch` | minify defaults/soft-fail, pydantic v1→v2 (`config.py`, `model/sample.py`), public `scipy.fft` API |
| `0002-pandas3-compat.patch` | pandas 3 typeset/string fixes, `utils/pandas_compat.py` |
| `0003-html-display.patch` | `ProfileReport.display()` / `_repr_html_()` helpers for Jupyter and PyConsole |
| `0004-configurable-font-scale.patch` | `html.style.font_scale` config option + `style.css` root font-size rule (for iframe embedding) |

## Gotchas

- **CRLF line endings**: several upstream files (e.g. `model/typeset.py`,
  `model/typeset_relations.py`, `model/handler.py`) are stored with CRLF.
  The patches are byte-accurate, so do NOT apply them with
  `git apply --whitespace=fix` and do not run whitespace/line-ending
  normalizers over `src/` — either will break the round trip.
- `_regen_patches.py` diffs bytes (not text) for the same reason.
- `src/data_profiling/version.py` is generated from `VERSION` by the sync
  script; never patch it.
- Patch headers are deterministic (no timestamps); regenerating without
  source changes must produce byte-identical patches.
