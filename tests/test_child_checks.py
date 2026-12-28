"""Tests of the warnings about children of elements."""

import os
import subprocess
import sys
import warnings
from collections.abc import Callable, Iterator
from typing import Any, override

import pytest

import ludic.html as h
from ludic import Blank, Component, GlobalAttrs
from ludic.base import BaseElement
from ludic.catalog.layouts import Stack
from ludic.catalog.typography import Paragraph
from ludic.checks import check_attributes
from ludic.child_checks import ChildWarning
from ludic.elements import Element
from ludic.types import AnyChildren, JavaScript, Safe

mistakes: Any = h  # The type checkers would report many of the mistakes
any_blank: Any = Blank
any_stack: Any = Stack
any_paragraph: Any = Paragraph


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


class OwnHtml(Element[Any, GlobalAttrs]):
    """It handles its children in its own way, for example it leaves some out."""

    html_name = "div"

    @override
    def to_html(self) -> str:
        return "<div>own</div>"


class OwnVoid(OwnHtml):
    html_name = "hr"
    void_element = True


class OwnName(Element[Any, GlobalAttrs]):
    html_name = "x-own"


this: Any = sys.modules[__name__]


def catch(function: Callable[[], object]) -> list[warnings.WarningMessage]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        function()
    return caught


class Greeting:
    def hello(self) -> str:
        return "hello"


async def load() -> str:
    return "text"


def not_awaited() -> None:
    coroutine = load()
    try:
        mistakes.p(coroutine)
    finally:
        coroutine.close()


DICT = "A dict as a child is in the page as the source of Python."
FALSE = "The child False is in the page as a word. Write '' for nothing."
CONVERTED = (
    "An element was converted to a string, so its tags are in the page as a text."
)
SCRIPT = "The characters <, > and & are escaped, which breaks the script."


@pytest.mark.parametrize(
    ("create", "message"),
    [
        (lambda: mistakes.p("a", {}, {"id": "x"}), f"p: {DICT}"),
        (lambda: mistakes.p(t"Hello { {} }"), f"p: {DICT}"),
        (lambda: any_blank({}), f"Blank: {DICT}"),
        (lambda: this.OwnName({}), f"OwnName: {DICT}"),
        (lambda: mistakes.ul(False), f"ul: {FALSE}"),
        (lambda: mistakes.div(h.p("a"), False), f"div: {FALSE}"),
        (lambda: mistakes.main(False), f"main: {FALSE}"),
        (lambda: any_stack(False).to_html(), f"div: {FALSE}"),
        (lambda: mistakes.p(b"x"), "p: bytes as a child is in the page"),
        (lambda: mistakes.p({"x"}), "p: set as a child is in the page"),
        (lambda: mistakes.p(load), "p: load is not called. Write load(...)."),
        (lambda: mistakes.p(Greeting().hello), "p: hello is not called."),
        (lambda: mistakes.p("x".upper), "p: upper is not called."),
        (lambda: mistakes.p(h.b), "p: b is not called. Write b(...)."),
        (not_awaited, "p: load(...) is not awaited."),
        (lambda: h.p(f"Hello {h.b('x')}"), f"p: {CONVERTED}"),
        (lambda: h.p("Hello " + str(h.b("x"))), f"p: {CONVERTED}"),
        (lambda: h.p(str(h.b("x"))), f"p: {CONVERTED}"),
        (lambda: h.p(str(t"Hello {h.b('x')}")), "p: A t-string was converted"),
        (lambda: h.script("if (a < b) c()"), f"script: {SCRIPT}"),
        (lambda: h.script("a && b()"), f"script: {SCRIPT}"),
        (lambda: mistakes.br("x"), "br: It cannot have children"),
    ],
)
def test_mistakes(create: Callable[[], object], message: str) -> None:
    (item,) = catch(create)
    assert item.category is ChildWarning
    assert str(item.message).startswith(message)
    assert item.filename == __file__


@pytest.mark.parametrize(
    "create",
    [
        lambda: h.td(False),
        lambda: mistakes.ul(None, t"{None}"),
        lambda: this.OwnHtml({}, False).to_html(),
        lambda: this.OwnVoid("x").to_html(),
        lambda: h.p(False, True, 0, ""),
        lambda: h.li(False),
        lambda: mistakes.div(True, 0, "", [h.b("x")]),
        lambda: h.div("a < b && c > d", "<b>text</b>"),
        lambda: h.div(Safe(str(h.b("x")))),
        lambda: h.p(t"Hello {h.b('x')} & <b>y</b>"),
        lambda: h.pre(str(h.b("x"))),
        lambda: h.code(f"{h.b('x')}"),
        lambda: h.textarea(str(h.b("x"))),
        lambda: mistakes.code(None, {"a": 1}, load),
        lambda: h.script("alert(1)"),
        lambda: h.script(JavaScript("a && b < c")),
        lambda: h.style("a > b { color: red }"),
        lambda: h.style({"a": {"color": "red"}}),
        lambda: h.br(),
    ],
)
def test_what_can_be_right(create: Callable[[], object]) -> None:
    assert [str(item.message) for item in catch(create)] == []


def test_place_of_the_mistake() -> None:
    class Card(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> h.div:
            return h.div(*self.children)

    # A component of Ludic is reported where it was created, not where it was rendered.
    line = sys._getframe().f_lineno + 1
    page = any_paragraph({})
    assert [item.lineno for item in catch(page.to_html)] == [line]

    (item,) = catch(Card(False).to_html)
    assert item.lineno == Card.render.__code__.co_firstlineno + 2


def test_the_same_place_is_reported_once() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("default")
        for _ in range(3):
            mistakes.p({})
    assert len(caught) == 1


def test_silent_if_the_place_is_not_known() -> None:
    page = any_paragraph({})
    del page.__dict__["_place"]
    assert catch(page.to_html) == []


def test_off_changes_nothing() -> None:
    expected = "<p>{}</p>"
    assert catch(lambda: mistakes.p({}))
    check_attributes(False)
    assert BaseElement.__str__.__module__ == "ludic.base"
    assert catch(lambda: mistakes.p({})) == []
    assert mistakes.p({}).to_html() == expected
    assert h.p(f"{h.b('x')}").to_html() == "<p>&lt;b&gt;x&lt;/b&gt;</p>"


def test_not_imported_when_off() -> None:
    code = (
        "import sys, ludic.html as h; h.p('x').to_html(); "
        "assert 'ludic.child_checks' not in sys.modules"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    subprocess.run([sys.executable, "-c", code], check=True, env=env)  # noqa: S603
