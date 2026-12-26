"""User code checked by mypy with the Ludic plugin."""

import re
from pathlib import Path

from mypy import api

# A line with a mistake ends with a comment naming the expected error code.
EXAMPLE = """\
from typing import Any

from ludic.attrs import Attrs, GlobalAttrs
from ludic.catalog.forms import Option, SelectField
from ludic.components import Component
from ludic.elements import Element, ElementStrict
from ludic.html import a, area, b, button, div, form, iframe, img, input, link, svg
from ludic.html import (
    fieldset, h1, h2, hgroup, legend, optgroup, option, output, p, select,
    selectedcontent, slot, span, textarea, title
)
from ludic.types import AnyChildren, NoChildren

class ButtonAttrs(GlobalAttrs, total=False):
    trailing_icon: bool

class Button(Element[AnyChildren, ButtonAttrs]):
    html_name = "x-button"

class ViewerAttrs(Attrs):
    url: str

class Viewer(Element[NoChildren, ViewerAttrs]):
    html_name = "x-viewer"

class Pair(ElementStrict[str, b, GlobalAttrs]):
    html_name = "x-pair"

Button(f"Go {b('back')}", trailing_icon=True, id="back")
Viewer(url="file.stl")
Pair("a", b("b"), id="pair")

# Attributes with space-separated tokens and with keywords
a("Me", rel="me noopener")
area(rel="noopener noreferrer")
form(rel="noopener noreferrer", method="dialog")
link(rel="alternate stylesheet")
iframe(sandbox="allow-forms allow-scripts", referrerpolicy="strict-origin")
img(referrerpolicy="strict-origin-when-cross-origin")
input(autocomplete="shipping street-address", formmethod="dialog")
button("Close", formmethod="dialog")
div("x", contenteditable="plaintext-only")

# Numbers, dates, lengths and URLs
input(type="number", min=0, max=10, step=1)
input(type="number", min=-0.5, max=0.5, step=0.01)
input(type="date", min="2026-01-01", max="2026-12-31", step="any")
svg(svg(width=24, height=1.5), width="100%", height="2em")
div("x", hx_push_url=True, hx_history_elt=True, hx_swap_oob=True)
div("x", hx_push_url="/account", hx_swap_oob="beforeend:#rows")

a("x", rel=True)  # arg-type
input(max=["2026-12-31"])  # arg-type
input(step="0.1 px")  # arg-type
div("x", hx_swap_oob=False)  # arg-type
div("x", hx_history_elt=False)  # arg-type
form(method="put")  # arg-type
img(referrerpolicy="same")  # arg-type
div("x", contenteditable="plaintext")  # arg-type

Button(trailing_icon="yes")  # arg-type
Button(trailing="yes")  # call-arg
Viewer()  # call-arg
Viewer("text", url="file.stl")  # arg-type
Pair("a", "b")  # arg-type

div(div(hidden="until-found"), div(hidden="true"), hidden=bool("x"))
div(div(popover="manual"), div(popover="hint"), popover=bool("x"))
div(hx_disable=True, hx_preserve=True)

input(aria_invalid="true", aria_errormessage="error", aria_autocomplete="list")
div("x", role="slider", aria_valuemin=0, aria_valuemax=1, aria_valuenow=0.5)
input(aria_invalid=True)  # arg-type
div("x", aria_level="2")  # arg-type

div(hidden="false")  # arg-type
div(popover="popover")  # arg-type
div(hx_disable=False)  # arg-type
div(hx_preserve=False)  # arg-type

div("x", style={"accent-color": "red", "inset-inline": 0, "row-gap": "1rem"})
div("x", style={"accent-colour": "red"})  # typeddict-unknown-key
div("x", style={"appearance": "nope"})  # typeddict-item

# Children of elements
output("5", for_="a b", name="sum")
output(b("5"), " apples")
output(f"{b('5')} apples")
fieldset(legend(h2("Contact")))
fieldset(legend("Name ", span("(required)")))
select(
    option("Plain", value="1"),
    option(img(src="/cz.svg", alt=""), span("Czechia"), value="cz"),
    option(div(b("Slovakia"), " (SK)"), value="sk"),
    optgroup(legend(b("Others")), option("Other")),
)
SelectField(
    Option("Plain", value="1"),
    Option(span("Czechia"), " (CZ)", value="cz"),
    Option(f"{b('Slovakia')} (SK)", value="sk"),
    name="country",
)
hgroup(h1("Ludic"), p("Documentation"), id="top")
slot(b("Untitled"), " page", name="title")
select(button(selectedcontent(class_="flag")), option(b("One")))
hgroup("x")  # arg-type
selectedcontent("x")  # arg-type
slot(name=1)  # arg-type
title(b("x"))  # arg-type
textarea(b("x"))  # arg-type

# A mapping unpacked into an element is reported once, not for every attribute
strings: dict[str, str] = {}
anything: dict[str, Any] = {}
global_attrs: GlobalAttrs = {}
input(**anything)
input(**{})
input(name="x", **global_attrs)
div(style={"color": "red"}, attrs={"x": "y"}, **anything)
Viewer(**strings)
input(name="x", **strings)  # arg-type
Pair("a", b("b"), **strings)  # arg-type

def local() -> None:
    class Local(Component[AnyChildren, ViewerAttrs]):
        def render(self) -> div:
            return div()

    Local("x", url="file.stl")
    Local("x", url=1)  # arg-type
    Local("x", url="/", href="/")  # call-arg
"""


def test_mypy_checks_children_and_attributes(tmp_path: Path) -> None:
    config = tmp_path / "mypy.ini"
    config.write_text("[mypy]\nplugins = ludic.mypy_plugin\n")
    module = tmp_path / "example.py"
    module.write_text(EXAMPLE)

    output, errors, _ = api.run(
        ["--config-file", str(config), "--cache-dir", str(tmp_path), str(module)]
    )
    assert not errors

    expected = [
        (str(number), line.rpartition("# ")[2])
        for number, line in enumerate(EXAMPLE.splitlines(), start=1)
        if "  # " in line
    ]
    reported = re.findall(r"example\.py:(\d+): error: .*\[([\w-]+)\]", output)
    assert sorted(reported) == sorted(expected), output
