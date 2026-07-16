"""Pandas 2/3 compatibility smoke tests for typeset + ProfileReport."""

from __future__ import annotations

import pandas as pd
import pytest

from data_profiling import ProfileReport
from data_profiling.config import Settings
from data_profiling.model.typeset import ProfilingTypeSet
from data_profiling.model.typeset_relations import (
    object_is_bool,
    series_is_string,
    to_category,
)
from data_profiling.utils.pandas_compat import (
    is_nullable_integer_dtype,
    series_as_strings,
)


def test_series_is_string_plain_strings():
    s = pd.Series(["a", "b", "c"])
    assert series_is_string(s, {})


def test_series_is_string_rejects_mixed_object():
    s = pd.Series(["a", 1, "c"], dtype=object)
    assert not series_is_string(s, {})


def test_to_category_preserves_na():
    s = pd.Series([1, None, 3], dtype="Int64")
    out = to_category(s, {})
    assert out.isna().sum() == 1
    assert str(out.dropna().iloc[0]) == "1"


def test_series_as_strings_preserves_na():
    s = pd.Series(["x", None, "y"])
    out = series_as_strings(s)
    assert out.isna().sum() == 1
    assert list(out.dropna()) == ["x", "y"]


def test_object_is_bool_python_bools():
    s = pd.Series([True, False, True], dtype=object)
    assert object_is_bool(s, {}) is True


def test_nullable_integer_dtype():
    s = pd.Series([1, 2, None], dtype="Int64")
    assert is_nullable_integer_dtype(s.dtype) is True
    assert is_nullable_integer_dtype(pd.Series([1, 2]).dtype) is False


def test_typeset_infers_text_and_numeric():
    cfg = Settings()
    typeset = ProfilingTypeSet(cfg)
    text = pd.Series(["alpha", "beta", "gamma", "delta", "epsilon"])
    # More uniques than low_categorical_threshold so Numeric is not coerced to Categorical
    nums = pd.Series(list(range(20)), dtype=float)
    assert str(typeset.infer_type(text)) == "Text"
    assert str(typeset.infer_type(nums)) == "Numeric"


def test_profile_report_minimal_html():
    df = pd.DataFrame(
        {
            "n": [1, 2, 3, 4, None],
            "cat": ["a", "b", "a", "c", "b"],
            "flag": [True, False, True, False, True],
        }
    )
    report = ProfileReport(
        df,
        minimal=True,
        progress_bar=False,
        correlations={"auto": {"calculate": False}, "phi_k": {"calculate": False}},
        html={"minify_html": False},
        interactions={"continuous": False},
        missing_diagrams={"bar": False, "matrix": False, "heatmap": False},
    )
    html = report.to_html()
    assert "Profiling Report" in html or "Overview" in html
    assert len(html) > 1000


@pytest.mark.skipif(
    int(pd.__version__.split(".", maxsplit=1)[0]) < 3,
    reason="pandas 3 string dtype check",
)
def test_pandas3_default_string_dtype_is_text():
    s = pd.Series(["a", "b", "c"])
    # pandas 3 infers dedicated str dtype for string columns
    assert pd.api.types.is_string_dtype(s)
    cfg = Settings()
    typeset = ProfilingTypeSet(cfg)
    assert str(typeset.infer_type(s)) == "Text"
