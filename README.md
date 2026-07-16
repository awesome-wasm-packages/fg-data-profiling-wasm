# fg-data-profiling-wasm

Pyodide-friendly sketch of [fg-data-profiling](https://github.com/Data-Centric-AI-Community/fg-data-profiling) (formerly ydata-profiling / pandas-profiling).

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
patches/          # small diffs applied on top of upstream src/
scripts/          # materialize.sh — clone upstream + apply patches
pyodide/          # install helper + dependency matrix
examples/         # browser demo sketch
pyproject.toml    # Pyodide-friendly dependency set
```

Source is **not** vendored until you materialize it (keeps this sketch small and reviewable).

## Build a wheel

```bash
chmod +x scripts/materialize.sh
./scripts/materialize.sh          # clones upstream develop → src/ + applies patches
python -m pip install build
python -m build                   # → dist/*-py3-none-any.whl
```

Current build artifact (after materialize):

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

Based on [Data-Centric-AI-Community/fg-data-profiling](https://github.com/Data-Centric-AI-Community/fg-data-profiling) (`develop`). MIT-licensed; see `LICENSE`.
