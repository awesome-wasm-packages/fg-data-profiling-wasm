"""Compute statistical description of datasets."""
import multiprocessing
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Tuple

import numpy as np
import pandas as pd
from tqdm import tqdm
from visions import VisionsTypeset

from data_profiling.config import Settings
from data_profiling.model.typeset import ProfilingTypeSet
from data_profiling.utils.compat import optional_option_context
from data_profiling.utils.dataframe import sort_column_names

BaseSummarizer: Any = "BaseSummarizer"  # type: ignore


def _threading_available() -> bool:
    """Pyodide/Emscripten cannot start OS threads."""
    if sys.platform == "emscripten":
        return False
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(lambda: True).result() is True
    except RuntimeError:
        return False


def _is_cast_type_defined(typeset: VisionsTypeset, series: str) -> bool:
    return isinstance(typeset, ProfilingTypeSet) and series in typeset.type_schema


def pandas_describe_1d(
    config: Settings,
    series: pd.Series,
    summarizer: BaseSummarizer,
    typeset: VisionsTypeset,
) -> dict:
    """Describe a series (infer the variable type, then calculate type-specific values).

    Args:
        config: report Settings object
        series: The Series to describe.
        summarizer: Summarizer object
        typeset: Typeset

    Returns:
        A Series containing calculated series description values.
    """

    # Make sure pd.NA is not in the series
    from data_profiling.utils.versions import is_pandas_3_or_newer

    with optional_option_context("future.no_silent_downcasting", True):
        series = series.fillna(np.nan)
        if is_pandas_3_or_newer():
            series = series.infer_objects()
        else:
            series = series.infer_objects(copy=False)

    has_cast_type = _is_cast_type_defined(typeset, series.name)  # type:ignore
    cast_type = (
        str(typeset.type_schema[series.name]) if has_cast_type else None
    )  # type:ignore

    if has_cast_type and not series.isna().all():
        vtype = typeset.type_schema[series.name]  # type:ignore

    elif config.infer_dtypes:
        # Infer variable types
        vtype = typeset.infer_type(series)
        series = typeset.cast_to_inferred(series)
    else:
        # Detect variable types from pandas dataframe (df.dtypes).
        # [new dtypes, changed using `astype` function are now considered]
        vtype = typeset.detect_type(series)

    typeset.type_schema[series.name] = vtype  # type:ignore
    summary = summarizer.summarize(config, series, dtype=vtype)
    # Cast type is only used on unsupported columns rendering pipeline
    # to indicate the correct variable type when inference is not possible
    summary["cast_type"] = cast_type

    return summary


def pandas_get_series_descriptions(
    config: Settings,
    df: pd.DataFrame,
    summarizer: BaseSummarizer,
    typeset: VisionsTypeset,
    pbar: tqdm,
) -> dict:
    def describe_column(name: str, series: pd.Series) -> Tuple[str, dict]:
        """Process a single series to get the column description."""
        pbar.set_postfix_str(f"Describe variable: {name}")
        description = pandas_describe_1d(config, series, summarizer, typeset)
        pbar.update()
        return name, description

    use_threads = _threading_available()
    if config.pool_size > 0:
        pool_size = config.pool_size
    elif use_threads:
        pool_size = multiprocessing.cpu_count()
    else:
        pool_size = 1

    series_description = {}

    if pool_size == 1 or not use_threads:
        for name, series in df.items():
            col_name, description = describe_column(name, series)  # type: ignore
            series_description[col_name] = description
    else:
        with ThreadPoolExecutor(max_workers=pool_size) as executor:
            future_to_col = {
                executor.submit(describe_column, name, series): name  # type:ignore
                for name, series in df.items()
            }

            for future in tqdm(future_to_col.keys(), total=len(future_to_col)):
                name, description = future.result()
                series_description[name] = description

    return sort_column_names(series_description, config.sort)
