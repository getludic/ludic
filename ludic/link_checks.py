"""A warning about pages that contain the styles only because nothing serves them.

``LudicApp`` and ``add_ludic`` in FastAPI link to the styles by themselves. Starlette
and Django need one line for it, and nobody sees that it is missing: the pages look
right, but the browser loads all styles with each of them.

The warning comes when the page is sent, so a page for an e-mail or a view called in
a test is silent. ``ludic.web.middleware`` and ``ludic.contrib.django`` know when that
is, whether the page is for htmx, and which line is missing.
"""

import warnings
from typing import NamedTuple

from . import checks
from .base import BaseElement
from .checks import UnlinkedStylesWarning
from .styles.collect import from_loaded
from .styles.themes import Theme


class Unlinked(NamedTuple):
    """The styles in a page, and the code that sent it."""

    size: int
    file: str
    line: int


def is_checked(debug: bool) -> bool:
    """Check if there should be a warning.

    With ``debug``, there is only this one. The others are about the code of a page, and
    a finished application with ``DEBUG`` would suddenly get many of them.
    """
    return debug or BaseElement._init_element is not checks._init_element


def find_unlinked(themes: list[Theme]) -> Unlinked | None:
    """Get what to warn about after a page was rendered, see `rendering_response`."""
    if not themes or not (frame := checks._find_application()):
        return None
    size = len(from_loaded(cache=True, theme=themes[0]).css.encode())
    return Unlinked(size, frame.f_code.co_filename, frame.f_lineno)


def warn_about_styles(unlinked: Unlinked, repair: str) -> None:
    """Warn that the page contains the styles, and say what to do."""
    warnings.warn_explicit(
        f"The page contains {unlinked.size / 1000:.0f} kB of styles, which the browser "
        f"loads again with every page. {repair} Then the pages link to them, and the "
        f"browser loads them once. If they should stay, write Head(styles_url='').",
        UnlinkedStylesWarning,
        unlinked.file,
        unlinked.line,
    )
