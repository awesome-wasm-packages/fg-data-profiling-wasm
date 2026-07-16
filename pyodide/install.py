"""Pyodide helper: install a Pyodide-friendly fg-data-profiling stack.

Run inside a Pyodide REPL / notebook after loading micropip:

    from pyodide_install import install_profiling
    await install_profiling()

Then:

    import pandas as pd
    from data_profiling import ProfileReport

    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "x"]})
    report = ProfileReport(df, minimal=True, explorative=True)
    html = report.to_html()
"""

from __future__ import annotations

# Packages already built into Pyodide 0.29 — prefer loadPackage for speed/caching.
PYODIDE_BUILTINS = [
    "numpy",
    "pandas",
    "scipy",
    "matplotlib",
    "statsmodels",
    "pillow",
    "pywavelets",
    "jinja2",
    "pyyaml",
    "pydantic",
    "tqdm",
    "requests",
    "wordcloud",
    "networkx",
    "micropip",
]

# Pure (or Pyodide-available) wheels via micropip / PyPI.
MICROPIP_PURE = [
    "seaborn",
    "multimethod==1.12",  # upstream pins <2
    "dacite",
    "filetype",
    "typeguard",
    "imagehash==4.3.2",
    "visions==0.7.6",
    "attrs",
]

# Optional: PyPI package name or wheel URL for fg-data-profiling-wasm.
PACKAGE_WHEEL: str | None = "fg-data-profiling-wasm"


async def install_profiling(*, wheel: str | None = PACKAGE_WHEEL, minimal: bool = True):
    """Install runtime deps, then the profiling package itself.

    Parameters
    ----------
    wheel:
        URL or path to the fg-data-profiling-wasm wheel. If None, assumes the
        package was already vendored into the Pyodide filesystem / sys.path.
    minimal:
        If True, skip heavier optional plotting extras beyond core EDA.
    """
    import pyodide_js

    await pyodide_js.loadPackage(PYODIDE_BUILTINS)

    import micropip

    await micropip.install(MICROPIP_PURE)

    if wheel:
        await micropip.install(wheel)

    # Import-time sanity check
    import data_profiling  # noqa: F401

    return True


def recommended_report_kwargs() -> dict:
    """Safe ProfileReport kwargs for browser WASM."""
    return {
        "minimal": True,
        "explorative": False,
        "progress_bar": False,
        "correlations": {
            "auto": {"calculate": True},
            "phi_k": {"calculate": False},
        },
        "html": {"minify_html": False},
        # Interactions + missing diagrams are expensive in WASM
        "interactions": {"continuous": False},
        "missing_diagrams": {"bar": False, "matrix": False, "heatmap": False},
    }
