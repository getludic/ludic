"""Elements of SVG for drawings, icons and charts::

    from ludic import svg

    svg.svg(
        svg.title("Orders of the week"),
        [svg.rect(x=i * 30, y=100 - n, width=20, height=n) for i, n in enumerate(data)],
        svg.g(svg.text("Mon", x=10, y=115, text_anchor="middle"), fill="currentColor"),
        view_box="0 0 220 120",
        role="img",
    )

All elements take the same attributes, those in ``DrawingAttrs``. So a type checker
finds a typo in a name, but not an attribute that belongs to another element. Names
have ``_`` instead of ``-`` and before a capital letter, as in ``gradient_units``.

Left out on purpose: ``script``, ``style``, ``foreignObject`` and everything that
animates (``animate``, ``animateMotion``, ``animateTransform``, ``set``). They can run
code or change an address after the page is loaded. Move things with CSS instead.
Filters, pictures and texts on a path are not here either.
"""

from typing import Literal, Never, Unpack

from .attrs import AttrText, _SvgAttrs
from .elements import Element
from .types import AnyChildren, Nested

type _Units = Literal["userSpaceOnUse", "objectBoundingBox"]


class _DrawingAttrs[T: AttrText, N: Literal[None]](_SvgAttrs[T, N], total=False):
    # Names with a capital letter in SVG are also in ``_SVG_NAMES`` of ``format.py``.
    # Places and sizes
    x: float | T | N
    y: float | T | N
    x1: float | T | N
    y1: float | T | N
    x2: float | T | N
    y2: float | T | N
    cx: float | T | N
    cy: float | T | N
    r: float | T | N
    rx: float | T | N
    ry: float | T | N
    d: T | N
    points: T | N
    path_length: float | T | N
    preserve_aspect_ratio: T | N

    # Text
    dx: float | T | N
    dy: float | T | N
    rotate: float | T | N
    text_anchor: Literal["start", "middle", "end"] | N
    dominant_baseline: T | N
    font_family: T | N
    font_size: float | T | N
    font_weight: float | T | N
    letter_spacing: float | T | N

    # Links, also to other parts of the drawing
    href: T | N
    target: T | N

    # Look
    color: T | N
    opacity: float | T | N
    fill_opacity: float | T | N
    pointer_events: T | N
    shape_rendering: T | N
    transform_origin: T | N
    vector_effect: Literal["none", "non-scaling-stroke"] | N

    # Gradients and patterns
    offset: float | T | N
    stop_color: T | N
    stop_opacity: float | T | N
    gradient_units: _Units | N
    gradient_transform: T | N
    spread_method: Literal["pad", "reflect", "repeat"] | N
    pattern_units: _Units | N
    pattern_content_units: _Units | N
    pattern_transform: T | N

    # Clipping, masks and markers
    clip_path_units: _Units | N
    mask: T | N
    mask_units: _Units | N
    mask_content_units: _Units | N
    marker_start: T | N
    marker_mid: T | N
    marker_end: T | N
    marker_width: float | T | N
    marker_height: float | T | N
    marker_units: Literal["strokeWidth", "userSpaceOnUse"] | N
    orient: float | T | N
    ref_x: float | T | N
    ref_y: float | T | N


class DrawingAttrs(_DrawingAttrs[str, Never], total=False):
    """Attributes of all elements in this module."""


class _Drawing(Element[AnyChildren, DrawingAttrs]):
    """The parent of all elements here, whose ``__init__`` type checkers read."""

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_DrawingAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class svg(_Drawing):
    html_name = "svg"


class g(_Drawing):
    html_name = "g"


class defs(_Drawing):
    html_name = "defs"


class symbol(_Drawing):
    html_name = "symbol"


class use(_Drawing):
    html_name = "use"


class title(_Drawing):
    html_name = "title"


class desc(_Drawing):
    html_name = "desc"


class a(_Drawing):
    html_name = "a"


class path(_Drawing):
    html_name = "path"


class rect(_Drawing):
    html_name = "rect"


class circle(_Drawing):
    html_name = "circle"


class ellipse(_Drawing):
    html_name = "ellipse"


class line(_Drawing):
    html_name = "line"


class polyline(_Drawing):
    html_name = "polyline"


class polygon(_Drawing):
    html_name = "polygon"


class text(_Drawing):
    html_name = "text"


class tspan(_Drawing):
    html_name = "tspan"


class linearGradient(_Drawing):
    html_name = "linearGradient"


class radialGradient(_Drawing):
    html_name = "radialGradient"


class stop(_Drawing):
    html_name = "stop"


class pattern(_Drawing):
    html_name = "pattern"


class clipPath(_Drawing):
    html_name = "clipPath"


class mask(_Drawing):
    html_name = "mask"


class marker(_Drawing):
    html_name = "marker"
