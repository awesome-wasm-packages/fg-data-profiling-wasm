#!/usr/bin/env python3
"""Merge upstream dependency pins into our pyproject.toml, dropping WASM blockers."""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore

# Hard deps that do not work (or are unnecessary) under Pyodide.
BLOCKED = {
    "numba",
    "minify-html",
    "minify_html",
    "phik",
}

# Fork-specific requirement overrides applied after each upstream sync.
# Keep these compatible with current Pyodide CDN builds (e.g. 314.x).
OVERRIDES = {
    # Upstream still pins pandas<3.0; this fork supports 3.x
    "pandas": "pandas>1.5,<4.0,!=1.4.0",
    "numpy": "numpy>=1.22,<2.5",
    "scipy": "scipy>=1.8,<1.19",
    "matplotlib": "matplotlib>=3.5,<3.11",
    # micropip cannot resolve visions[type_image_path]; imagehash/Pillow are direct deps
    "visions": "visions>=0.7.5,<0.8.2",
}

START = "# >>> upstream-deps:start"
END = "# <<< upstream-deps:end"
NATIVE_START = "# >>> upstream-native:start"
NATIVE_END = "# <<< upstream-native:end"


def _norm_name(req: str) -> str:
    name = re.split(r"[<>=!~\[\s]", req, maxsplit=1)[0].strip()
    return name.lower().replace("_", "-")


def _format_list(items: list[str], indent: str = "    ") -> str:
    if not items:
        return "[]"
    body = ",\n".join(f'{indent}"{item}"' for item in items)
    return "[\n" + body + ",\n" + indent[:-4] + "]"


def load_upstream_deps(path: Path) -> tuple[list[str], list[str]]:
    data = tomllib.loads(path.read_text())
    deps = list(data.get("project", {}).get("dependencies") or [])
    keep: list[str] = []
    native: list[str] = []
    for dep in deps:
        name = _norm_name(dep)
        if name in BLOCKED:
            native.append(dep)
        elif name in OVERRIDES:
            keep.append(OVERRIDES[name])
        else:
            keep.append(dep)
    # Ensure blocked packages still appear in native even if already absent upstream
    for name in ("minify-html>=0.15.0", "phik>=0.12.5,<0.13", "numba>=0.60,<0.63"):
        if _norm_name(name) not in {_norm_name(x) for x in native}:
            # only add if it was in BLOCKED set intent
            if _norm_name(name) in BLOCKED:
                native.append(name)
    return keep, native


def replace_marked_block(text: str, start: str, end: str, replacement: str) -> str:
    pattern = re.compile(
        re.escape(start) + r".*?" + re.escape(end),
        flags=re.DOTALL,
    )
    if not pattern.search(text):
        raise SystemExit(f"missing markers {start!r} .. {end!r} in pyproject.toml")
    return pattern.sub(start + "\n" + replacement + "\n" + end, text)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"usage: {sys.argv[0]} UPSTREAM_PYPROJECT OUR_PYPROJECT")
    upstream = Path(sys.argv[1])
    ours = Path(sys.argv[2])
    keep, native = load_upstream_deps(upstream)

    text = ours.read_text()
    deps_block = f"dependencies = {_format_list(keep)}"
    native_block = f"native = {_format_list(native)}"
    text = replace_marked_block(text, START, END, deps_block)
    text = replace_marked_block(text, NATIVE_START, NATIVE_END, native_block)
    ours.write_text(text)

    print(f"synced {len(keep)} core deps, {len(native)} native extras from {upstream}")
    dropped = sorted({_norm_name(x) for x in native})
    print("native/blocked:", ", ".join(dropped))


if __name__ == "__main__":
    main()
