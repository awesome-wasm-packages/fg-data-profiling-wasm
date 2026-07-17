#!/usr/bin/env python3
"""Regenerate patch series from current src/ against a clean upstream checkout.

0001 = Pyodide defaults (minify) against clean upstream
0002 = pandas 3 / Pyodide runtime compat against clean+0001
0003 = HTML display helpers against clean+0001+0002
0004 = configurable font scale against clean+0001+0002+0003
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
    # profile_report minify hunk is preserved from existing 0001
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
    # profile_report pandas hunks preserved from existing 0002 (display lives in 0003)
    "src/data_profiling/profile_report.py",
    "src/data_profiling/visualisation/plot.py",
]

PANDAS3_ADDED = [
    "src/data_profiling/utils/pandas_compat.py",
]

DISPLAY_MODIFIED = [
    "src/data_profiling/profile_report.py",
]

# Pyodide / Python 3.14 fixes that also live in 0001 (regenerated from src/):
# - sample.py: pydantic.v1 -> pydantic v2 (matches the config.py migration)
# - describe_timeseries_pandas.py: use the public scipy.fft API instead of
#   scipy.fft._pocketfft, which is not importable under Pyodide
PYODIDE_FIX_FILES = [
    "src/data_profiling/model/sample.py",
    "src/data_profiling/model/pandas/describe_timeseries_pandas.py",
]

FONT_SCALE_FILES = [
    "src/data_profiling/config.py",
    "src/data_profiling/config_default.yaml",
    "src/data_profiling/config_minimal.yaml",
    "src/data_profiling/report/presentation/flavours/html/templates/wrapper/assets/style.css",
]


def _diff_file(a: pathlib.Path, b: pathlib.Path, rel: str) -> str | None:
    # capture bytes: text=True would translate CRLF to LF and corrupt hunks
    # for upstream files stored with CRLF line endings (e.g. model/typeset*.py)
    proc = subprocess.run(["diff", "-u", str(a), str(b)], capture_output=True)
    if proc.returncode not in (0, 1):
        raise SystemExit(proc.stderr.decode() or f"diff failed for {rel}")
    if proc.returncode == 0:
        return None
    # Rewrite paths and drop diff timestamps so regenerations stay stable.
    lines = proc.stdout.decode("utf-8").splitlines(True)
    lines[0] = f"--- a/{rel}\n"
    lines[1] = f"+++ b/{rel}\n"
    return "".join(lines)


def _diff_added(b: pathlib.Path, rel: str) -> str:
    proc = subprocess.run(["diff", "-u", "/dev/null", str(b)], capture_output=True)
    lines = []
    for line in proc.stdout.decode("utf-8").splitlines(True):
        if line.startswith("+++ "):
            lines.append(f"+++ b/{rel}\n")
        elif line.startswith("--- "):
            lines.append("--- /dev/null\n")
        else:
            lines.append(line)
    return "".join(lines)


def _extract_file_hunk(patch_text: str, rel: str) -> str:
    """Return the unified-diff chunk for ``rel`` from an existing patch file."""
    marker = f"--- a/{rel}"
    # Some patches use timestamped --- lines without a/ prefix style from diff -u
    alt = f"--- a/{rel}\t"
    idx = patch_text.find(marker)
    if idx < 0:
        # Fall back: look for "--- a/src/..." or bare path after ---
        for line in patch_text.splitlines():
            if line.startswith("--- ") and rel in line:
                idx = patch_text.index(line)
                break
    if idx < 0:
        raise SystemExit(f"existing patch missing hunk for {rel}")

    rest = patch_text[idx:]
    # Next file starts at a subsequent --- a/ or --- /dev/null at line start
    lines = rest.splitlines(True)
    out = [lines[0]]
    for line in lines[1:]:
        if line.startswith("--- a/") or line.startswith("--- /dev/null"):
            break
        out.append(line)
    # normalize to one trailing newline; otherwise the blank separator line
    # added by _write_patch's join accumulates on every regeneration
    return "".join(out).rstrip("\n") + "\n"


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


# NOTE: patches are applied without --whitespace=fix — some upstream files
# have CRLF line endings and the patches are byte-accurate; "fixing" the
# whitespace would strip the CRs and break the byte-for-byte round trip.
def _git_apply(base: pathlib.Path, patch: pathlib.Path) -> None:
    subprocess.run(
        ["git", "init", "-q"],
        cwd=base,
        check=True,
    )
    subprocess.run(
        ["git", "apply", str(patch)],
        cwd=base,
        check=True,
    )


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {sys.argv[0]} CLEAN_UPSTREAM_ROOT")
    clean = pathlib.Path(sys.argv[1])

    # --- 0001: minify + Pyodide fixes ---
    # Diff against our tree with 0004 reverse-applied, so the 0001 config
    # diffs (which share config.py and the yaml files with 0004) do not
    # absorb the font-scale hunks.
    ours_tmp = tempfile.TemporaryDirectory()
    ours = pathlib.Path(ours_tmp.name)
    shutil.copytree(ROOT / "src", ours / "src")
    subprocess.run(["git", "init", "-q"], cwd=ours, check=True)
    subprocess.run(
        ["git", "apply", "-R", str(PATCH_DIR / "0004-configurable-font-scale.patch")],
        cwd=ours,
        check=True,
    )

    old_0001 = (PATCH_DIR / "0001-pyodide-friendly-defaults.patch").read_text()
    chunks_0001: list[str] = []
    for rel in MINIFY_FILES + PYODIDE_FIX_FILES:
        if rel.endswith("profile_report.py"):
            continue
        body = _diff_file(clean / rel, ours / rel, rel)
        if body:
            chunks_0001.append(body)

    chunks_0001.append(_extract_file_hunk(old_0001, "src/data_profiling/profile_report.py"))

    _write_patch(
        PATCH_DIR / "0001-pyodide-friendly-defaults.patch",
        "Make fg-data-profiling Pyodide-friendly",
        chunks_0001,
        "- Default minify_html to False (skip Rust minify-html)\n"
        "- Soft-fail minify when the extension is missing\n"
        "- Keep phi_k / numba as soft deps (already soft-imported)\n"
        "- Migrate config.py / sample.py from pydantic.v1 to pydantic v2\n"
        "- Use public scipy.fft API (scipy.fft._pocketfft breaks under Pyodide)",
    )

    # --- 0002: against clean+0001 ---
    old_0002 = (PATCH_DIR / "0002-pandas3-compat.patch").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        shutil.copytree(clean / "src", base / "src")
        _git_apply(base, PATCH_DIR / "0001-pyodide-friendly-defaults.patch")

        chunks_0002: list[str] = []
        for rel in PANDAS3_MODIFIED:
            if rel.endswith("profile_report.py"):
                chunks_0002.append(
                    _extract_file_hunk(old_0002, "src/data_profiling/profile_report.py")
                )
                continue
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

    # --- 0003: against clean+0001+0002 ---
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        shutil.copytree(clean / "src", base / "src")
        subprocess.run(["git", "init", "-q"], cwd=base, check=True)
        for name in (
            "0001-pyodide-friendly-defaults.patch",
            "0002-pandas3-compat.patch",
        ):
            subprocess.run(
                ["git", "apply", str(PATCH_DIR / name)],
                cwd=base,
                check=True,
            )

        chunks_0003: list[str] = []
        for rel in DISPLAY_MODIFIED:
            body = _diff_file(base / rel, ROOT / rel, rel)
            if body:
                chunks_0003.append(body)

    if not chunks_0003:
        raise SystemExit("0003 would be empty; no display diffs found in src/")

    _write_patch(
        PATCH_DIR / "0003-html-display.patch",
        "HTML display helpers for Jupyter / PyConsole",
        chunks_0003,
        "Applied after 0001 and 0002.\n\n"
        "- ProfileReport.display() via js.render (PyConsole) or notebook iframe\n"
        "- _repr_html_() returns an iframe HTML string (no IPython required)",
    )

    # --- 0004: against clean+0001+0002+0003 ---
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        shutil.copytree(clean / "src", base / "src")
        subprocess.run(["git", "init", "-q"], cwd=base, check=True)
        for name in (
            "0001-pyodide-friendly-defaults.patch",
            "0002-pandas3-compat.patch",
            "0003-html-display.patch",
        ):
            subprocess.run(
                ["git", "apply", str(PATCH_DIR / name)],
                cwd=base,
                check=True,
            )

        chunks_0004: list[str] = []
        for rel in FONT_SCALE_FILES:
            body = _diff_file(base / rel, ROOT / rel, rel)
            if body:
                chunks_0004.append(body)

    if not chunks_0004:
        raise SystemExit("0004 would be empty; no font-scale diffs found in src/")

    _write_patch(
        PATCH_DIR / "0004-configurable-font-scale.patch",
        "Configurable report font scale",
        chunks_0004,
        "Applied after 0003-html-display.patch.\n\n"
        "- Add html.style.font_scale option (default 1.0) to Style config\n"
        "- Emit html { font-size: <scale*100>% } in style.css when scale != 1\n"
        "- Scales all rem-based sizing, for embedding the report in an iframe",
    )


if __name__ == "__main__":
    main()
