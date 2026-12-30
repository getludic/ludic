import inspect
from collections.abc import Callable
from pathlib import Path
from typing import Any, get_type_hints

import pytest

from ludic import compiled, html, svg
from ludic.base import BaseElement
from ludic.checks import UnknownAttributeWarning, check_attributes
from ludic.format import _SVG_ELEMENTS, _SVG_NAMES
from ludic.types import JavaScript

from .test_compiler import load

ELEMENTS: dict[str, Any] = {
    name: cls
    for name, cls in vars(svg).items()
    if inspect.isclass(cls) and issubclass(cls, svg._Drawing) and name != "_Drawing"
}
HOSTILE = "\"'><script>alert(1)</script>"


def test_elements() -> None:
    assert len(ELEMENTS) == 24
    for name, cls in ELEMENTS.items():
        assert cls("x", id="y").to_html() == f'<{name} id="y">x</{name}>'
    # The names of these two mean something else in HTML
    assert ELEMENTS.keys() == _SVG_ELEMENTS | {"a", "title"}


def test_dangerous_elements_are_left_out() -> None:
    names = "script style foreignObject animate animateMotion animateTransform set"
    for name in names.split():
        assert not hasattr(svg, name)


def test_names_of_attributes() -> None:
    assert svg.DrawingAttrs.__optional_keys__ >= _SVG_NAMES.keys()
    element = svg.marker(
        view_box="0 0 1 1",
        preserve_aspect_ratio="none",
        ref_x=5,
        marker_units="strokeWidth",
        stroke_width=1.5,
        text_anchor="middle",
        marker_end="url(#a)",
    )
    attrs = (
        'viewBox="0 0 1 1" preserveAspectRatio="none" refX="5" '
        'markerUnits="strokeWidth" stroke-width="1.5" text-anchor="middle" '
        'marker-end="url(#a)"'
    )
    assert element.to_html() == f"<marker {attrs}></marker>"
    assert element.to_string() == f"<marker {attrs} />"
    raw = svg.rect(attrs={"stdDeviation": 2, "ref_x": 1}).to_html()
    assert raw == '<rect stdDeviation="2" ref_x="1"></rect>'


def test_names_in_other_elements_stay() -> None:
    attrs: Any = {"ref_x": 1, "path_length": 2}
    assert html.div(**attrs).to_html() == '<div ref-x="1" path-length="2"></div>'


def test_numbers() -> None:
    assert svg.rect(x=0, y=-1.5, width=1e3, rx=None).to_html() == (
        '<rect x="0" y="-1.5" width="1000.0"></rect>'
    )
    assert html.circle(cx=5, cy=0, r=1.5, stroke_width=2).to_html() == (
        '<circle cx="5" cy="0" r="1.5" stroke-width="2"></circle>'
    )
    assert html.line(x1=0, x2="5").to_html() == '<line x1="0" x2="5"></line>'


@pytest.mark.parametrize("name", get_type_hints(svg.DrawingAttrs))
def test_hostile_values(name: str) -> None:
    if name in ("dataset", "attrs", "style", "classes") or name.startswith("on_"):
        return  # They have their own tests in test_hostile_input.py
    for value in (HOSTILE, t"{HOSTILE}"):
        attrs: Any = {name: value}
        result = svg.rect(**attrs).to_html()
        assert "<script" not in result
        assert result.count('"') == 2


def test_hostile_text() -> None:
    for cls in ELEMENTS.values():
        assert "<script" not in cls(HOSTILE, [HOSTILE], t"{HOSTILE}").to_html()


@pytest.mark.parametrize("cls", [svg.a, svg.use])
@pytest.mark.parametrize(
    "url", ["javascript:alert(1)", " JaVaScRiPt:alert(1)", "java\nscript:alert(1)"]
)
def test_hostile_addresses(cls: Any, url: str) -> None:
    other = html.a(href=url).to_html().removeprefix("<a").removesuffix("></a>")
    assert "unsafe:" in other
    for value in (url, t"{url}"):
        assert cls(href=value).to_html().startswith(f"<{cls.html_name}{other}>")
    raw = cls(attrs={"xlink:href": url}).to_html()
    assert f"xlink:{other.strip()}" in raw
    marked: Any = JavaScript("javascript:go()")
    assert 'href="javascript:go()"' in cls(href=marked).to_html()


SOURCE = """
from ludic import svg
from ludic.svg import linearGradient

def drawing(x, url):
    return svg.svg(
        svg.title("Orders"),
        svg.a(svg.rect(x=x, ref_x=x, width=10, stroke_width=1.5), href=url),
        linearGradient(svg.stop(offset=x), gradient_units="userSpaceOnUse"),
        svg.text(x, x=1),
        view_box="0 0 1 1",
    )
"""


def test_compiled(tmp_path: Path) -> None:
    normal = load(tmp_path / "normal.py", SOURCE).drawing
    fast: Callable[..., BaseElement] = compiled(
        load(tmp_path / "fast.py", SOURCE).drawing
    )
    assert vars(fast)["__skipped__"] == []
    assert 'refX="1"' in fast(1, "/").to_html()
    for x in (0, 1, 1.5, "2", None, True, HOSTILE, t"{HOSTILE}"):
        for url in ("/", "javascript:alert(1)", HOSTILE, None):
            assert fast(x, url).to_html() == normal(x, url).to_html()
            assert fast(x, url).to_string() == normal(x, url).to_string()


def test_checks_find_a_typo() -> None:
    check_attributes()
    try:
        with pytest.warns(UnknownAttributeWarning, match="Did you mean 'width'"):
            svg.rect(widht=5)  # type: ignore[call-arg]
    finally:
        check_attributes(False)


def test_example() -> None:
    from examples.chart import Chart

    chart = Chart({"Mon": 10, "<b>": 20}).to_html()
    assert 'height="20"' in chart and 'y1="85.0"' in chart
    assert "Mon 10, &lt;b&gt; 20" in chart and "<b>" not in chart
