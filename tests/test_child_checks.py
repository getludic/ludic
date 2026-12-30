"""Tests of the warnings about children of elements."""

import os
import subprocess
import sys
import warnings
from collections import UserList, defaultdict, namedtuple
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from io import StringIO
from ipaddress import IPv4Address
from itertools import count
from pathlib import Path
from typing import Any, override
from uuid import UUID

import pytest
from markupsafe import Markup

import ludic.html as h
from ludic import Blank, Component, GlobalAttrs
from ludic.base import BaseElement
from ludic.catalog.layouts import Cluster, Stack
from ludic.catalog.typography import Link, Paragraph
from ludic.checks import ChildWarning, check_attributes
from ludic.elements import Element
from ludic.types import AnyChildren, JavaScript, Safe

mistakes: Any = h  # The type checkers would report many of the mistakes
any_blank: Any = Blank
any_stack: Any = Stack
any_cluster: Any = Cluster
any_paragraph: Any = Paragraph


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


@dataclass
class Person:
    name: str


Point = namedtuple("Point", "x y")


class Color(Enum):
    RED = "red"


class Named:
    @override
    def __str__(self) -> str:
        return "name"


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


class Inner(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> h.div:
        return h.div(*self.children)


class Outer(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> Inner:
        return Inner(*self.children)


class Unclear(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> BaseElement:
        return h.b(*self.children)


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


REPR = "as a child is in the page as its repr()."
DICT = "dict as a child is in the page as its repr(). Attributes are keyword"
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
        (
            lambda: mistakes.dl({"a": 1}),
            f"dl: {DICT} arguments: id='x' or **attrs. To show the data, write "
            "Pairs({...}) or Table([{...}]).",
        ),
        (lambda: any_cluster({"a": 1}).to_html(), f"div: {DICT}"),
        (lambda: mistakes.script({}), "script: A dictionary is in the script as its"),
        (lambda: this.OwnName({}), f"OwnName: {DICT}"),
        (lambda: mistakes.ul(False), f"ul: {FALSE}"),
        (lambda: mistakes.div(h.p("a"), False), f"div: {FALSE}"),
        (lambda: mistakes.main(False), f"main: {FALSE}"),
        (lambda: any_stack(False).to_html(), f"div: {FALSE}"),
        (
            lambda: mistakes.p(b"x"),
            "p: bytes as a child is in the page as its repr(). Write .dec",
        ),
        (
            lambda: mistakes.p({"x"}),
            "p: set as a child is in the page as its repr(). It has no",
        ),
        (lambda: mistakes.li(Person("Ann")), f"li: Person {REPR} Pass one of its"),
        (lambda: mistakes.li(object()), f"li: object {REPR} Pass one of its"),
        (lambda: h.li(t"{Person('Ann')}"), f"li: Person {REPR} Pass one of its"),
        (lambda: mistakes.p(Point(1, 2)), f"p: Point {REPR} Unpack it with *"),
        (lambda: mistakes.p(UserList("ab")), f"p: UserList {REPR} Unpack it"),
        (lambda: mistakes.p(defaultdict(int)), f"p: defaultdict {REPR} Attributes"),
        (lambda: mistakes.p(count()), f"p: count {REPR} It can be endless"),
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
        (lambda: h.p("a", h.ul(h.li("b"))), "p: A ul cannot be in a p. Browsers end"),
        (lambda: h.p(t"a {h.div('b')}"), "p: A div cannot be in a p."),
        (lambda: h.p(Cluster("a")), "p: Cluster is a div, which cannot be in a p."),
        (lambda: Paragraph(Cluster("a")).to_html(), "p: Cluster is a div, which"),
        (lambda: h.p(this.Outer()), "p: Outer is a div, which cannot be in a p."),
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
        # They have a text of their own.
        lambda: mistakes.p(1 + 2j, Decimal(1), Fraction(1, 2), Path("x"), UUID(int=1)),
        lambda: mistakes.p(date.today(), datetime.now(), timedelta(1), Color.RED),
        lambda: mistakes.p(ValueError("x"), IPv4Address("127.0.0.1"), Named()),
        lambda: mistakes.p(Markup("<b>x</b>"), StringIO("x")),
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
        lambda: h.p(h.b("a"), h.button(h.div("b")), Link("c", to="/"), this.Unclear()),
        lambda: h.div(Cluster("a"), h.p("b")),
        lambda: h.span(Cluster("a")),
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
