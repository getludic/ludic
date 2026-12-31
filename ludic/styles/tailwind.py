"""The styles of Ludic on a page with Tailwind CSS 4.

Tailwind has its rules in cascade layers, and any CSS outside of a layer is stronger. So
the styles of Ludic are in its layer ``components``: after its reset in ``base`` and
before its classes in ``utilities``.
"""

import re
from typing import Final

# The order is the one of Tailwind. A layer is stronger than those named before it, so
# this has to be the first, otherwise ``components`` would be before the reset.
#
# Then come the values of the browser that the reset takes from the look of Ludic, and
# two names that both have: the filter of ``invert`` would turn the colors of a ``Box``
# around twice, and a ``Table`` with ``display: table`` would not scroll on a phone.
LAYERS: Final = """\
@layer properties, theme, base, components, utilities;
@layer components {
:where(h1, h2, h3, h4, h5, h6, button, input, select, optgroup, textarea) \
{ font-weight: revert; }
:where(ul, ol, menu) { list-style: revert; }
:where(img, svg, video, canvas, audio, iframe, embed, object) \
{ display: revert; vertical-align: revert; }
}
@layer utilities {
.box.invert { --tw-invert: ; }
div.table:has(> table) { display: block; }
}"""
"""The start of the styles on a page with Tailwind."""

# The package exists since version 4, so an address without a version is right too
_SCRIPT: Final = re.compile(
    r"@tailwindcss/browser(?:@(?:[~^v]?4(?!\d)|latest\b)|(?![\w@.-]))"
    r"|/tailwindcss-browser/4\.",  # cdnjs
    re.IGNORECASE,
)
_SCRIPT_TAG: Final = re.compile(r"<script\s[^<>]*\bsrc\s*=[^<>]*>", re.IGNORECASE)


def is_tailwind(src: str) -> bool:
    """Check if it is the address of the script of Tailwind 4 for browsers."""
    return bool(_SCRIPT.search(src))


def has_tailwind(html: str) -> bool:
    """Check if there is the script of Tailwind 4 in the HTML."""
    return any(is_tailwind(tag[0]) for tag in _SCRIPT_TAG.finditer(html))


def put_in_layer(css: str) -> str:
    """Put the CSS in the layer of Tailwind for components."""
    return f"@layer components {{\n{css}\n}}"


def import_in_layer(url: str) -> str:
    """Load a file with CSS in this layer, which the element ``link`` cannot do."""
    text = re.sub(r'["\\\n\r\f]', lambda match: f"\\{ord(match[0]):x} ", url)
    return f'@import url("{text}") layer(components);'
