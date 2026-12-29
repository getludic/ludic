"""What the modules share."""

import re
from collections.abc import Callable
from typing import Any

from ..ludic_cases import styled_page

type Case = tuple[Callable[[], Any], Callable[[Any], str]]
"""Builds the elements or the context of a template, and renders the result."""

HTMX_CONFIG = '{"defaultSwapStyle": "outerHTML", "defaultSwap": "outerHTML"}'
VIEWPORT = "width=device-width, initial-scale=1"


def get_css() -> str:
    """Get the styles of the catalog, which the other libraries only copy."""
    match = re.search("<style[^>]*>(.*)</style>", styled_page().to_html(), re.S)
    assert match
    return match.group(1)
