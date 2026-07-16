# Pyodide dependency matrix (0.29)

| Package | Role | How it loads | Notes |
|---|---|---|---|
| numpy, pandas, scipy | core EDA | `pyodide.loadPackage` | largest download cost |
| matplotlib, statsmodels, wordcloud | plots / stats | `loadPackage` | slow in WASM; use `minimal=True` |
| pillow, pywavelets | image columns | `loadPackage` | only needed for image-path types |
| jinja2, pyyaml, pydantic, tqdm, requests, networkx | report / config | `loadPackage` | |
| seaborn, multimethod, dacite, filetype, typeguard, imagehash, visions, attrs | pure wheels | `micropip.install` | pin `multimethod<2` |
| **numba** | declared upstream | **drop** | soft-imported only to silence warnings |
| **minify-html** | HTML minify | **drop** | Rust ext; default `minify_html=False` |
| **phik** | φk correlation | **drop** | C++/pybind11; default `phi_k.calculate=False` |

## Recommended `ProfileReport` kwargs

```python
ProfileReport(
    df,
    minimal=True,
    progress_bar=False,
    correlations={"auto": {"calculate": True}, "phi_k": {"calculate": False}},
    html={"minify_html": False},
    interactions={"continuous": False},
    missing_diagrams={"bar": False, "matrix": False, "heatmap": False},
)
```

## Bundle-size reality

Expect a first-load of tens of MB (pandas + scipy + matplotlib + statsmodels). Prefer caching Pyodide packages and profiling small/sample frames in the browser.
