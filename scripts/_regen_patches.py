#!/usr/bin/env python3
"""Regenerate patch series from current src/ against a clean upstream checkout.

0001 = Pyodide defaults (minify) against clean upstream
0002 = pandas 3 compat against clean+0001
"""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
import tempfile
import textwrap

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATCH_DIR = ROOT / "patches"

MINIFY_FILES = [
    "src/data_profiling/config.py",
    "src/data_profiling/config_default.yaml",
    "src/data_profiling/config_minimal.yaml",
    # profile_report minify hunk is kept in 0001; pandas bits go to 0002
    "src/data_profiling/profile_report.py",
]

PANDAS3_MODIFIED = [
    "src/data_profiling/model/typeset_relations.py",
    "src/data_profiling/model/typeset.py",
    "src/data_profiling/model/pandas/describe_numeric_pandas.py",
    "src/data_profiling/model/pandas/describe_categorical_pandas.py",
    "src/data_profiling/model/pandas/describe_text_pandas.py",
    "src/data_profiling/model/pandas/summary_pandas.py",
    "src/data_profiling/utils/dataframe.py",
    "src/data_profiling/utils/versions.py",
    "src/data_profiling/profile_report.py",
    "src/data_profiling/visualisation/plot.py",
]

PANDAS3_ADDED = [
    "src/data_profiling/utils/pandas_compat.py",
]


def _diff_file(a: pathlib.Path, b: pathlib.Path, rel: str) -> str | None:
    proc = subprocess.run(
        ["diff", "-u", str(a), str(b)], capture_output=True, text=True
    )
    if proc.returncode not in (0, 1):
        raise SystemExit(proc.stderr or f"diff failed for {rel}")
    if proc.returncode == 0:
        return None
    return proc.stdout.replace(f"--- {a}", f"--- a/{rel}").replace(
        f"+++ {b}", f"+++ b/{rel}"
    )


def _diff_added(b: pathlib.Path, rel: str) -> str:
    proc = subprocess.run(
        ["diff", "-u", "/dev/null", str(b)], capture_output=True, text=True
    )
    lines = []
    for line in proc.stdout.splitlines(True):
        if line.startswith("+++ "):
            lines.append(f"+++ b/{rel}\n")
        elif line.startswith("--- "):
            lines.append("--- /dev/null\n")
        else:
            lines.append(line)
    return "".join(lines)


def _write_patch(path: pathlib.Path, subject: str, body_lines: list[str], notes: str) -> None:
    header = textwrap.dedent(
        f"""\
        From: awesome-wasm-packages <noreply@local>
        Subject: [PATCH] {subject}

        {notes}

        ---
        """
    )
    path.write_text(header + "\n".join(body_lines))
    print(f"wrote {path}")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {sys.argv[0]} CLEAN_UPSTREAM_ROOT")
    clean = pathlib.Path(sys.argv[1])

    # --- 0001: minify-only ---
    # For profile_report.py, take minify hunk from existing 0001 if present in ours,
    # by temporarily building a minify-only version: apply only minify edits via the
    # checked-in 0001 against clean, then... Actually simplest: keep 0001 files that
    # are minify-only (configs), and for profile_report extract from existing patch
    # OR rebuild 0001 from clean→ours but strip non-minify by using a filtered approach:
    # apply current 0001 to clean in a temp dir for configs+profile minify baseline.
    #
    # Practical approach used here:
    # 1) Start from clean
    # 2) Copy our config yaml/py minify defaults into a temp "minify tree"
    # 3) For profile_report, start from clean and re-apply only the minify try/except
    #    by using the currently checked-in 0001 patch itself (do not regen profile from ours).
    # So 0001 is regenerated for config* only; profile_report hunk is preserved from old 0001.

    old_0001 = (PATCH_DIR / "0001-pyodide-friendly-defaults.patch").read_text()
    chunks_0001: list[str] = []
    for rel in MINIFY_FILES:
        if rel.endswith("profile_report.py"):
            continue
        body = _diff_file(clean / rel, ROOT / rel, rel)
        if body:
            chunks_0001.append(body)

    # Preserve profile_report section from existing 0001
    marker = "diff --git a/src/data_profiling/profile_report.py"
    if marker in old_0001:
        chunks_0001.append(old_0001[old_0001.index(marker) :])
    else:
        raise SystemExit("existing 0001 missing profile_report hunk; cannot regen safely")

    _write_patch(
        PATCH_DIR / "0001-pyodide-friendly-defaults.patch",
        "Make fg-data-profiling Pyodide-friendly",
        chunks_0001,
        "- Default minify_html to False (skip Rust minify-html)\n"
        "- Soft-fail minify when the extension is missing\n"
        "- Keep phi_k / numba as soft deps (already soft-imported)",
    )

    # --- 0002: against clean+0001 ---
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        shutil.copytree(clean / "src", base / "src")
        subprocess.run(
            ["git", "init", "-q"], cwd=base, check=True
        )
        subprocess.run(
            [
                "git",
                "apply",
                "--whitespace=fix",
                str(PATCH_DIR / "0001-pyodide-friendly-defaults.patch"),
            ],
            cwd=base,
            check=True,
        )
        chunks_0002: list[str] = []
        for rel in PANDAS3_MODIFIED:
            body = _diff_file(base / rel, ROOT / rel, rel)
            if body:
                chunks_0002.append(body)
        for rel in PANDAS3_ADDED:
            chunks_0002.append(_diff_added(ROOT / rel, rel))

    _write_patch(
        PATCH_DIR / "0002-pandas3-compat.patch",
        "pandas 3 compatibility",
        chunks_0002,
        "Applied after 0001-pyodide-friendly-defaults.patch.\n\n"
        "- NA-preserving string conversion / typeset updates\n"
        "- Public hash_pandas_object + nullable-int helpers\n"
        "- Drop pkg_resources; widen string/object dtype checks",
    )


if __name__ == "__main__":
    main()
