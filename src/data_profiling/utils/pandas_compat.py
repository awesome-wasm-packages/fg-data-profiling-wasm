"""Pandas 2.x / 3.x compatibility helpers."""

from __future__ import annotations

from typing import Any

import pandas as pd
from pandas.api import types as pdt

from data_profiling.utils.versions import pandas_major_version


def is_pandas_3_or_newer() -> bool:
    return pandas_major_version() >= 3


def is_string_like_dtype(series: pd.Series) -> bool:
    """True for object, StringDtype, or pandas 3 ``str`` dtype (not categorical)."""
    if isinstance(series.dtype, pd.CategoricalDtype):
        return False
    return bool(pdt.is_string_dtype(series) or pdt.is_object_dtype(series))


def is_nullable_integer_dtype(dtype: Any) -> bool:
    """True for pandas nullable integer extension dtypes (Int8/Int64/…)."""
    if not pdt.is_integer_dtype(dtype):
        return False
    # NumPy integer dtypes are not extension dtypes
    return pdt.is_extension_array_dtype(dtype)


def series_as_strings(series: pd.Series) -> pd.Series:
    """Stringify values while preserving missing values across pandas 2/3.

    pandas < 3 ``astype(str)`` often materializes NA as ``\"nan\"`` / ``\"<NA>\"``.
    pandas 3 preserves NA. Prefer the NA-preserving ``string`` dtype.
    """
    try:
        return series.astype("string")
    except (TypeError, ValueError):
        # Fallback for exotic object payloads
        mask = series.isna()
        out = series.astype(str)
        if mask.any():
            out = out.mask(mask)
        return out.astype("string")


def stringify_non_null(series: pd.Series) -> pd.Series:
    """Convert non-null values to Python ``str`` (nulls already dropped)."""
    if series.empty:
        return series.astype(str)
    # After dropna, astype(str) is safe on both pandas 2 and 3
    return series.astype(str)
