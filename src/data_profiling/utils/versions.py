try:
    from importlib.metadata import version
except ImportError:  # pragma: no cover
    from importlib_metadata import version  # type: ignore


def pandas_version() -> list:
    return list(map(int, version("pandas").split(".")[:3]))


def pandas_major_version() -> int:
    return pandas_version()[0]


def is_pandas_1() -> bool:
    return pandas_major_version() == 1


def is_pandas_3_or_newer() -> bool:
    return pandas_major_version() >= 3
