"""Minimal ProfileReport usage once the wasm wheel is installed in Pyodide."""

from __future__ import annotations


def demo(df=None):
    import pandas as pd
    from data_profiling import ProfileReport

    if df is None:
        df = pd.DataFrame(
            {
                "n": [1, 2, 2, 3, None],
                "cat": ["a", "b", "a", "c", "b"],
            }
        )

    report = ProfileReport(
        df,
        title="Pyodide demo",
        minimal=True,
        progress_bar=False,
        correlations={
            "auto": {"calculate": True},
            "phi_k": {"calculate": False},
        },
        html={"minify_html": False},
        interactions={"continuous": False},
        missing_diagrams={"bar": False, "matrix": False, "heatmap": False},
    )
    return report.to_html()


if __name__ == "__main__":
    # Desktop smoke test after: ./scripts/materialize.sh && pip install -e .
    print(demo()[:500])
