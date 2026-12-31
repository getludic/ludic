"""Custom HTML elements (web components) defined by subclassing ``Element``."""

import json
import re
from pathlib import Path
from typing import Literal, override

from mypy import api

from ludic import Component
from ludic.attrs import Attrs, GlobalAttrs
from ludic.elements import Element
from ludic.html import b, div, span
from ludic.types import AnyChildren, NoChildren


class MdButtonAttrs(GlobalAttrs, total=False):
    disabled: bool
    href: str
    trailing_icon: bool
    touch_target: Literal["none", "wrapper"]


class MdOutlinedButton(Element[AnyChildren, MdButtonAttrs]):
    html_name = "md-outlined-button"


class ModelViewerAttrs(Attrs):
    url: str


class ModelViewer(Element[NoChildren, ModelViewerAttrs]):
    html_name = "model-viewer"


def test_tag_and_children() -> None:
    assert (
        MdOutlinedButton("Back").to_html()
        == "<md-outlined-button>Back</md-outlined-button>"
    )
    # A custom element always needs a closing tag, even without children.
    assert (
        ModelViewer(url="file.stl").to_html()
        == '<model-viewer url="file.stl"></model-viewer>'
    )


def test_attributes() -> None:
    assert MdOutlinedButton(
        "Next",
        trailing_icon=True,
        disabled=False,
        touch_target="none",
        id="next",
        classes=["wide"],
        hx_get="/next",
        on_click="go()",
        dataset={"step": 2},
    ).to_html() == (
        '<md-outlined-button trailing-icon="trailing-icon" touch-target="none" '
        'id="next" class="wide" hx-get="/next" onclick="go()" data-step="2">'
        "Next</md-outlined-button>"
    )


def test_raw_attributes() -> None:
    button = MdOutlinedButton("Next", attrs={"@click": "go", "max_width": 3})
    assert button.to_html() == (
        '<md-outlined-button @click="go" max_width="3">Next</md-outlined-button>'
    )


def test_escaping() -> None:
    assert MdOutlinedButton("<i>", href='/?q="><script>').to_html() == (
        '<md-outlined-button href="/?q=&quot;&gt;&lt;script&gt;">'
        "&lt;i&gt;</md-outlined-button>"
    )
    assert ModelViewer(url=json.dumps({"a": "<b>"})).to_html() == (
        '<model-viewer url="{&quot;a&quot;: &quot;&lt;b&gt;&quot;}"></model-viewer>'
    )


def test_in_tstring() -> None:
    assert div(t"Go {MdOutlinedButton('Back')} or {'<stay>'}").to_html() == (
        "<div>Go <md-outlined-button>Back</md-outlined-button> or &lt;stay&gt;</div>"
    )
    button = MdOutlinedButton(t"Go {b('back')} {span('←', slot='icon')}")
    assert button.to_html() == (
        '<md-outlined-button>Go <b>back</b> <span slot="icon">←</span>'
        "</md-outlined-button>"
    )


def test_in_component() -> None:
    class BackButton(Component[AnyChildren, MdButtonAttrs]):
        classes = ["back"]

        @override
        def render(self) -> MdOutlinedButton:
            return MdOutlinedButton(*self.children, **self.attrs_for(MdOutlinedButton))

    assert div(BackButton("Back", trailing_icon=True)).to_html() == (
        '<div><md-outlined-button trailing-icon="trailing-icon" class="back">'
        "Back</md-outlined-button></div>"
    )


def test_mypy_checks_children_and_attributes(tmp_path: Path) -> None:
    config = tmp_path / "mypy.ini"
    config.write_text("[mypy]\nplugins = ludic.mypy_plugin\n")
    module = tmp_path / "example.py"
    module.write_text(
        """\
from ludic.attrs import Attrs, GlobalAttrs
from ludic.elements import Element, ElementStrict
from ludic.html import b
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

Button(t"Go {b('back')}", trailing_icon=True, id="back", slot="start")
Viewer(url="file.stl")
Pair("a", b("b"), id="pair")

Button(trailing_icon="yes")  # arg-type
Button(trailing="yes")  # call-arg
Viewer()  # call-arg
Viewer("text", url="file.stl")  # arg-type
Pair("a", "b")  # arg-type

def local() -> None:
    class Local(Element[AnyChildren, ButtonAttrs]):
        html_name = "x-local"

    Local("Go", trailing_icon=True)
    Local("Go", trailing="yes")  # call-arg
"""
    )
    output, errors, _ = api.run(
        ["--config-file", str(config), "--cache-dir", str(tmp_path), str(module)]
    )
    assert not errors

    expected = [
        (str(number), line.rpartition("# ")[2])
        for number, line in enumerate(module.read_text("utf-8").splitlines(), start=1)
        if "  # " in line
    ]
    reported = re.findall(r"example\.py:(\d+): error: .*\[([\w-]+)\]", output)
    assert reported == expected, output
