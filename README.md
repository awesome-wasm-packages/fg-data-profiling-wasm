# fg-data-profiling-wasm

Pyodide-friendly fork of [fg-data-profiling](https://github.com/Data-Centric-AI-Community/fg-data-profiling) (formerly ydata-profiling / pandas-profiling).

**You do not compile this package to WASM.** Upstream already ships as a pure-Python wheel (`py2.py3-none-any`). This fork only does dependency surgery so it can install and run under Pyodide.

## What changed vs upstream

| Change | Why |
|---|---|
| Drop hard deps: `numba`, `minify-html`, `phik` | Native / JIT; broken or impractical in browser WASM |
| Default `html.minify_html = False` | Avoid lazy-importing the Rust `minify-html` extension |
| Soft-fail if minify is requested but missing | Safer in constrained environments |
| Keep `phi_k` off (already upstream default) | Avoid needing `phik` |
| Package name `fg-data-profiling-wasm` | Distinguish the Pyodide wheel from upstream |

Optional native extras remain under `[project.optional-dependencies] native` for desktop use.

## Layout

```
src/                  # vendored upstream + patches
patches/              # Pyodide-friendly diffs reapplied on each sync
scripts/sync-upstream.sh
upstream.lock.json    # pinned upstream ref + commit
pyodide/              # install helper + dependency matrix
pyproject.toml        # Pyodide-friendly dependency set
```

## Upgrading from upstream

Pinned upstream lives in [`upstream.lock.json`](upstream.lock.json).

```bash
# Is upstream ahead of our lock?
make check-upstream
# or: ./scripts/sync-upstream.sh --check

# Pull latest develop (or whatever ref is in the lock), re-apply patches,
# refresh dependency pins, update the lockfile
make sync
# or: ./scripts/sync-upstream.sh

# Sync a release tag / other ref
make sync-ref REF=v4.9.0
# or: ./scripts/sync-upstream.sh --ref v4.9.0

# After a successful sync, bump our PyPI version
./scripts/sync-upstream.sh --bump patch

# If a patch no longer applies: fix src/ by hand, then regenerate the patch series
./scripts/sync-upstream.sh --regen-patches
```

Typical release flow after upstream moves:

```bash
./scripts/sync-upstream.sh --ref develop --bump patch
python -m build
# review git diff, commit, push, twine upload dist/*
```

A weekly GitHub Action (`.github/workflows/upstream-check.yml`) opens/comments on an issue when the lock is behind.

## Build a wheel

```bash
python -m pip install build
python -m build    # → dist/fg_data_profiling_wasm-*-py2.py3-none-any.whl
```

Current artifact:

- `dist/fg_data_profiling_wasm-0.1.0-py2.py3-none-any.whl` (purelib; PyPI-compatible)

## Use in Pyodide

```python
import pyodide_js
await pyodide_js.loadPackage([
    "numpy", "pandas", "scipy", "matplotlib", "statsmodels",
    "pillow", "pywavelets", "jinja2", "pyyaml", "pydantic",
    "tqdm", "requests", "wordcloud", "networkx", "micropip",
])

import micropip
await micropip.install([
    "seaborn", "multimethod==1.12", "dacite", "filetype",
    "typeguard", "imagehash==4.3.2", "visions==0.7.6", "attrs",
    "fg-data-profiling-wasm",
])

import pandas as pd
from data_profiling import ProfileReport

df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "x"]})
report = ProfileReport(
    df,
    minimal=True,
    progress_bar=False,
    correlations={"phi_k": {"calculate": False}},
    html={"minify_html": False},
)
html = report.to_html()
```

Helpers live in [`pyodide/install.py`](pyodide/install.py); dependency notes in [`pyodide/DEPS.md`](pyodide/DEPS.md).

## Difficulty (recap)

| Goal | Difficulty |
|---|---|
| Install this pure wheel in Pyodide | Easy |
| Usable `ProfileReport` (core EDA, `minimal=True`) | Medium |
| Full upstream fidelity (`phik`, minify, numba-shaped features) | Hard / skip |

## Upstream

Based on [Data-Centric-AI-Community/fg-data-profiling](https://github.com/Data-Centric-AI-Community/fg-data-profiling). Tracked commit is in `upstream.lock.json`. MIT-licensed; see `LICENSE`.
