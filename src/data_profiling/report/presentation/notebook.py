"""Notebook / console display helpers (no IPython or ipywidgets required)."""
from __future__ import annotations

import html
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Union

if TYPE_CHECKING:
    from IPython.display import HTML
    from IPython.lib.display import IFrame
    from data_profiling import ProfileReport

from data_profiling.config import IframeAttribute, Settings


def get_iframe_html(config: Settings, profile: "ProfileReport") -> str:
    """Build an iframe HTML string embedding the report (no IPython required).

    Uses ``srcdoc`` so the full report HTML is inlined. Suitable for Jupyter,
    Pyodide consoles, and other HTML hosts.
    """
    width = config.notebook.iframe.width
    height = config.notebook.iframe.height
    src = html.escape(profile.to_html())
    return (
        f'<iframe width="{width}" height="{height}" srcdoc="{src}" '
        f'frameborder="0" allowfullscreen></iframe>'
    )


def get_notebook_iframe_srcdoc(config: Settings, profile: "ProfileReport") -> "HTML":
    """Get the IPython HTML object with iframe with the srcdoc attribute."""
    from IPython.display import HTML

    return HTML(get_iframe_html(config, profile))


def get_notebook_iframe_src(config: Settings, profile: "ProfileReport") -> "IFrame":
    """Get the IPython IFrame object pointing at a temporary HTML file."""
    tmp_file = Path("./ipynb_tmp") / f"{uuid.uuid4().hex}.html"
    tmp_file.parent.mkdir(exist_ok=True)
    profile.to_file(tmp_file)
    from IPython.lib.display import IFrame

    return IFrame(
        str(tmp_file),
        width=config.notebook.iframe.width,
        height=config.notebook.iframe.height,
    )


def get_notebook_iframe(
    config: Settings, profile: "ProfileReport"
) -> Union["IFrame", "HTML"]:
    """Return an IPython display object for the profile report iframe."""
    attribute = config.notebook.iframe.attribute
    if attribute == IframeAttribute.src:
        return get_notebook_iframe_src(config, profile)
    if attribute == IframeAttribute.srcdoc:
        return get_notebook_iframe_srcdoc(config, profile)
    raise ValueError(
        f'Iframe Attribute can be "src" or "srcdoc" (current: {attribute}).'
    )
