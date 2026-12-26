"""Pre-rendered functions must render the same HTML as without the decorator."""

import inspect
import os
import random
import re
import sys
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from contextvars import ContextVar
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from functools import cache, partial
from operator import attrgetter
from typing import Any, override

import pytest
from starlette.testclient import TestClient

from benchmarks import ludic_cases
from benchmarks.prerendered_cases import CASES as BENCHMARKS
from ludic import Blank, Block, Component, prerender, prerendering
from ludic.base import BaseElement
from ludic.catalog.buttons import ButtonLink, ButtonPrimary
from ludic.catalog.cards import Card
from ludic.catalog.forms import InputField
from ludic.catalog.headers import H2, H3
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import Box, Cluster, Stack
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.catalog.typography import CodeBlock, Link, Paragraph
from ludic.format import format_element
from ludic.html import (
    a,
    b,
    br,
    button,
    div,
    i,
    iframe,
    img,
    input,
    li,
    option,
    p,
    script,
    span,
    style,
    td,
    textarea,
    title,
    tr,
    ul,
)
from ludic.styles.collect import from_loaded
from ludic.styles.themes import (
    DarkTheme,
    LightTheme,
    get_default_theme,
    set_default_theme,
)
from ludic.types import AnyChildren, JavaScript, Safe
from ludic.web import LudicApp

HOSTILE = """"><script>alert('&amp;')</script>%s%(x)d{0}\\1;"""
TEXTS = [
    *("", "text", "a & b", "&amp;", "\"q\" 'q'", "</style></title>", "%", "%s", "0;"),
    *(HOSTILE, "javascript:alert(1)", "ž🐎 \x00\n\t", "\ue0000\ue001", "checkbox"),
]
VALUES: list[Any] = [
    *TEXTS,
    *(None, True, False, 0, 1, -5, 10**30, 0.0, -0.0, 1.5, float("inf")),
    *(float("nan"), Safe(""), Safe("<b>&</b>"), Safe(HOSTILE), JavaScript("a < b")),
]


def same[**P](
    function: Callable[P, BaseElement], *args: P.args, **kwargs: P.kwargs
) -> str:
    """Check that the HTML is the same, also when only the slots are filled."""
    expected = function(*args, **kwargs).to_html()
    prerendered = prerender(function)
    assert prerendered(*args, **kwargs).to_html() == expected
    assert prerendered(*args, **kwargs).to_html() == expected
    assert div(prerendered(*args, **kwargs)).to_html() == f"<div>{expected}</div>"
    return expected


def get_error(function: Callable[..., Any], *args: Any) -> str:
    with pytest.raises(TypeError, match="is pre-rendered") as info:
        prerender(function)(*args).to_html()
    return str(info.value)


def count_runs[**P, T: BaseElement](
    function: Callable[P, T],
) -> tuple[Callable[P, T], list[int]]:
    runs: list[int] = []

    def counting(*args: P.args, **kwargs: P.kwargs) -> T:
        runs.append(1)
        return function(*args, **kwargs)

    setattr(counting, "__signature__", inspect.signature(function))  # noqa: B010
    return prerender(counting), runs


# What works


def test_runs_only_for_the_first_values() -> None:
    row, runs = count_runs(lambda id, name: tr(td(name), hx_get=t"/{id}"))
    assert row(1, "Joe").to_html() == '<tr hx-get="/1"><td>Joe</td></tr>'
    count = len(runs)
    for index in range(2, 20):
        name = f"<{index}>"
        assert row(index, name).to_html() == (
            f'<tr hx-get="/{index}"><td>&lt;{index}&gt;</td></tr>'
        )
    assert len(runs) == count


def place(x: Any) -> BaseElement:
    return div(x, t"a {x} b", b(x), Block(x, x), script(x), textarea(x), title(x))


def place_in_attributes(x: Any) -> BaseElement:
    text: Any = t"a {x}{x}"
    return div(
        a("text", href=x, class_=x, lang=x, download=x, title=text, id=x),
        option("text", value=x, selected=x),
        img(src="a.png", alt=x),
        iframe(sandbox=x),
        input(value=x, required=x),
        input(value=x, type="checkbox", name=x),
        div(style={"color": x, "width": "1px"}, classes=["a", x], class_="b"),
        Block(classes=[x, "a"], class_=x, attrs={"@click": x}, dataset={"id": x}),
        button(hx_get=x, hx_boost=x, aria_label=x, aria_hidden=x, popover=x),
        div(**{"x-data": x, "unknown_name": x}),
    )


def decide(x: Any) -> BaseElement:
    """Everything here is decided by the type, by the truth or by a singleton."""
    match x:
        case None:
            matched = "none"
        case True:
            matched = "true"
        case str():
            matched = "text"
        case int() | float():
            matched = "number"
        case _:
            matched = "other"
    return ul(
        li(matched),
        li("none" if x is None else "some"),
        li("true" if x is True else x),
        li(x or "-"),
        li("yes" if x else "no", hidden=not x),
        li("safe" if isinstance(x, Safe) else "unsafe"),
        li(x.__class__.__name__),
        li("text" if hasattr(x, "nope") else "none"),
    )


@pytest.mark.parametrize("function", [place, place_in_attributes, decide])
def test_all_values(function: Callable[[Any], BaseElement]) -> None:
    prerendered = prerender(function)
    for value in [*VALUES, *reversed(VALUES)]:
        assert prerendered(value).to_html() == function(value).to_html(), repr(value)
        same(function, value)


def test_values_which_are_equal_do_not_share_html() -> None:
    text = prerender(lambda x: p(x))
    values = [1, True, 1.0, "1", 0, False, 0.0, -0.0, "", None]
    assert [text(value).to_html()[3:-4] for value in values] == [
        *("1", "True", "1.0", "1", "0", "False", "0.0", "-0.0", "", "None"),
    ]


def test_elements_as_values() -> None:
    def card(content: AnyChildren) -> BaseElement:
        return Card(H3("Title"), div(content, t"{content} text"))

    for content in (b(HOSTILE), Blank("a", b("c")), Block("x"), CustomHtml("x")):
        same(card, content)


class CustomHtml(div):
    @override
    def to_html(self) -> str:
        return f"[{super().to_html()}]"


def test_type_of_input_keeps_an_empty_value() -> None:
    def field(type: Any, value: Any) -> BaseElement:
        return div(input(type=type, value=value), input(type=type))

    prerendered = prerender(field)
    for value in ("", None, "x", "", 0):
        for type_ in ("text", "checkbox", "text", "RADIO", "", "submit"):
            expected = field(type_, value).to_html()
            assert prerendered(type_, value).to_html() == expected

    values: list[dict[str, Any]]
    values = [{"attrs": {"value": ""}}, {"value_": ""}, {"value": [""]}, {}]
    for attrs in values:
        for name in ("type", "type_"):

            def other(type: Any) -> BaseElement:
                return input(**{name: type}, **attrs)  # noqa: B023

            prerendered_other = prerender(other)
            for type_ in ("text", "checkbox", "text"):
                assert prerendered_other(type_).to_html() == other(type_).to_html()


def test_element_which_is_rendered_but_left_out() -> None:
    def function(x: Any) -> BaseElement:
        return div(DarkTheme().use(p(br(x))), x)

    prerendered = prerender(function)
    for _ in range(2):
        assert (
            prerendered(Themed("a")).to_html()
            == function(Themed("a")).to_html()
            == '<div><p><br></p><div title="dark" class="themed">a</div></div>'
        )


def test_loop_and_nesting() -> None:
    @prerender
    def Cell(value: AnyChildren) -> td:
        return td(b(value))

    @prerender
    def Row(id: int, *, name: str, active: bool = True) -> tr:
        return tr(Cell(id), Cell("static"), Cell(name), hidden=not active)

    @prerender
    def List(rows: AnyChildren, count: int) -> div:
        return div(t"{count} rows", rows, id="list")

    rows = [Row(index, name=f"<{index}>", active=index != 1) for index in range(3)]
    assert List(Blank(*rows), len(rows)).to_html() == (
        '<div id="list">3 rows'
        "<tr ><td><b>0</b></td><td><b>static</b></td><td><b>&lt;0&gt;</b></td></tr>"
        '<tr hidden="hidden">'
        "<td><b>1</b></td><td><b>static</b></td><td><b>&lt;1&gt;</b></td></tr>"
        "<tr ><td><b>2</b></td><td><b>static</b></td><td><b>&lt;2&gt;</b></td></tr>"
        "</div>"
    )
    assert List(Row(1, name="a"), 1).to_html() == List(Row(1, name="a"), 1).to_html()


def test_element_with_a_slot_inside_of_a_nested_function() -> None:
    @prerender
    def Frame(content: AnyChildren) -> div:
        return div(content, class_="frame")

    def page(name: str) -> BaseElement:
        return div(Frame(b(name, title=name)), Frame(name))

    prerendered = prerender(page)
    for name in ("a", HOSTILE, "", "b"):
        assert prerendered(name).to_html() == page(name).to_html()


def test_recursion() -> None:
    @prerender
    def Tree(text: str, more: bool) -> BaseElement:
        return div(li(text), Tree(text, False) if more else "")

    assert Tree("a", True).to_html() == "<div><li>a</li><div><li>a</li></div></div>"
    assert (
        Tree("<", True).to_html() == "<div><li>&lt;</li><div><li>&lt;</li></div></div>"
    )

    @prerender
    def Endless(text: str) -> BaseElement:
        return div(Endless(text))

    profiler = sys.getprofile()
    with pytest.raises(RecursionError):
        Endless("a").to_html()
    assert sys.getprofile() is profiler


def test_arguments() -> None:
    def function(a: Any, /, x: Any = "x", *, y: Any = 1, z: Any) -> BaseElement:
        return p(t"{a} {x} {y} {z}")

    prerendered = prerender(function)
    assert prerendered("a", z=2).to_html() == "<p>a x 1 2</p>"
    assert prerendered("a", "b", z=2, y="c").to_html() == "<p>a b c 2</p>"
    assert prerendered("a", z=2, x="b").to_html() == "<p>a b 1 2</p>"

    def two(x: Any, y: Any = 2) -> BaseElement:
        return p(x, y)

    simple: Any = prerender(two)
    assert simple(1).to_html() == "<p>12</p>"
    assert simple(y=1, x=3).to_html() == "<p>31</p>"
    for args, kwargs in [
        ((), {}),
        ((1, 2, 3), {}),
        ((1,), {"x": 1}),
        ((), {"y": 1}),
        ((1,), {"nope": 1}),
        ((), {"nope": 1}),
        ((), {"nope": 1, "y": 1}),
    ]:
        with pytest.raises(TypeError, match="argument"):
            simple(*args, **kwargs)


def test_signature_is_kept() -> None:
    def function(id: int, name: str = "x") -> tr:
        """Docs."""
        return tr(td(name, id))

    prerendered = prerender(function)
    assert inspect.signature(prerendered) == inspect.signature(function)
    assert getattr(prerendered, "__name__", None) == "function"
    assert prerendered.__doc__ == "Docs."


# The theme and the context


class Themed(Component[Any, Any]):
    classes = ["themed"]

    @override
    def render(self) -> BaseElement:
        return div(*self.children, title=self.theme.name)


def test_theme_of_the_parent() -> None:
    def function(x: Any) -> BaseElement:
        return div(Themed(x), DarkTheme().use(Block(x, Themed("dark"))))

    prerendered = prerender(function)
    light, dark = LightTheme(), DarkTheme()
    # Rendering an element can change it, so every tree needs its own.
    makers: list[Callable[[], Any]]
    makers = [lambda: "text", lambda: Themed("inner"), lambda: b("text")]
    for make in makers:
        for theme in (None, dark, light, None, dark):
            expected, result = div(function(make())), div(prerendered(make()))
            if theme:
                theme.use(expected), theme.use(result)
            assert result.to_html() == expected.to_html()


def test_default_theme() -> None:
    themed = prerender(lambda x: Themed(x))
    inside = prerender(lambda x: div(themed("static"), x))
    assert 'title="light"' in themed("a").to_html()
    assert 'title="light"' in inside("a").to_html()
    set_default_theme(DarkTheme())
    try:
        assert 'title="dark"' in themed("a").to_html()
        assert 'title="dark"' in inside("a").to_html()
    finally:
        set_default_theme(LightTheme())
    assert 'title="light"' in themed("a").to_html()


def test_themes_created_again_and_again_are_right() -> None:
    themed, runs = count_runs(lambda x: Themed(x))
    for index in range(prerendering.MAX_PLANS + 10):
        theme = LightTheme(name=f"theme-{index}")
        assert theme.use(div(themed("a"))).to_html() == (
            f'<div><div title="theme-{index}" class="themed">a</div></div>'
        )
    assert themed("a").to_html() == Themed("a").to_html()


def test_context_of_the_result() -> None:
    def function(x: Any) -> BaseElement:
        element = DarkTheme().use(div(Themed(x)))
        return element

    result = prerender(function)("a")
    assert result.context["theme"].name == "dark"
    assert 'title="dark"' in result.to_html()
    assert 'title="light"' in LightTheme().use(result).to_html()
    assert LightTheme().use(result).attrs == {}  # Creates the tree
    assert 'title="light"' in result.to_html()
    result.context = {"theme": DarkTheme()}
    assert result.context["theme"].name == "dark"
    assert 'title="dark"' in result.to_html()


class ReadsContext(Component[Any, Any]):
    @override
    def render(self) -> BaseElement:
        return div(*self.children, str(self.context.get("request")))


def test_context_raises() -> None:
    error = get_error(lambda x: div(ReadsContext(x)), "a")
    assert "ReadsContext.render() reads the context" in error


def test_styles_are_collected_as_usual() -> None:
    def function(x: Any) -> BaseElement:
        return Card(x)

    page = HtmlPage(Head(), Body(prerender(function)("text")))
    assert page.to_html() == HtmlPage(Head(), Body(function("text"))).to_html()
    assert ".card" in page.to_html()


def test_styles_inside_raise() -> None:
    assert "styles of the loaded" in get_error(
        lambda x: HtmlPage(Head(title=x), Body("")), "a"
    )
    assert "styles of the loaded" in get_error(
        lambda x: div(x, style({"a": {"color": "red"}})), "a"
    )
    assert "reads the context" in get_error(
        lambda x: div(x, style(lambda theme: {}, theme=DarkTheme())), "a"
    )


# The result behaves like the tree


def test_result_is_a_proxy_of_the_tree() -> None:
    def function(x: Any) -> td:
        return td(x, "b", id=x)

    result, tree = prerender(function)("a"), function("a")
    assert isinstance(result, td)
    assert isinstance(result, BaseElement)
    assert not isinstance(result, tr)
    assert result.children == tree.children
    assert result.attrs["id"] is not None
    assert (result.text, len(result), list(result)) == ("ab", 2, ["a", "b"])
    assert result == prerender(function)("a")
    assert result == tree
    assert result != prerender(function)("c")
    assert repr(result) == repr(tree)
    assert result.to_string() == tree.to_string()
    html = '<td id="a">ab</td>'
    assert str(result) == bytes(result).decode() == html
    assert result.__html__() == result._repr_html_() == format_element(result) == html
    with pytest.raises(AttributeError):
        getattr(result, "nope")  # noqa: B009
    with pytest.raises(AttributeError):
        getattr(result, "__nope__")  # noqa: B009


def test_changed_result_is_rendered() -> None:
    result = prerender(lambda x: td(x))("a")
    result.attrs["id"] = "b"
    assert result.to_html() == '<td id="b">a</td>'

    result = prerender(lambda x: td(x))("a")
    result.children = ("c",)
    result.attrs = {"id": "d"}
    assert result.to_html() == '<td id="d">c</td>'


def test_parent_which_looks_at_the_type_of_its_children() -> None:
    cell = prerender(lambda x: td(x, class_="cell"))
    for value in ("a", "b"):
        assert TableRow(cell(value), "c").to_html() == (
            f'<tr><td class="cell">{value}</td><td>c</td></tr>'
        )

    @prerender
    def Head(name: str) -> TableHead:
        return TableHead(name)

    table = Table(Head("a"), prerender(lambda x: TableRow(x))("b"))
    assert table.header == ("a",)
    assert table.getlist("a") == ["b"]


class Wrapper(Component[Any, Any]):
    classes = ["wrapper"]

    @override
    def render(self) -> BaseElement:
        return prerender(self.attrs["function"])(*self.children)  # type: ignore[no-any-return]


def test_component_can_return_it() -> None:
    for function in (
        lambda x: div(x, classes=["a"]),
        lambda x: Card(x),
        lambda x: LightTheme(name="own").use(Themed(x)),
    ):
        for theme in (LightTheme(), DarkTheme()):

            class Expected(Component[Any, Any]):
                classes = ["wrapper"]

                @override
                def render(self) -> BaseElement:
                    return self.attrs["function"](*self.children)  # type: ignore[no-any-return]

            assert (
                theme.use(div(Wrapper("a", function=function))).to_html()
                == theme.use(div(Expected("a", function=function))).to_html()
            )

    class Plain(Component[Any, Any]):
        @override
        def render(self) -> BaseElement:
            return prerender(lambda x: div(x))("a")

    assert Plain().to_html() == "<div>a</div>"


def test_response() -> None:
    app = LudicApp()

    class Request(Component[Any, Any]):
        @override
        def render(self) -> BaseElement:
            return b(self.context["request"].url.path)

    frame = prerender(lambda name, content: div(name, content, class_="frame"))

    @app.get("/people/{name}")
    @prerender
    def person(name: str) -> div:
        return div(name, id="person")

    @app.get("/request/{name}")
    def request(name: str) -> BaseElement:
        return frame(name, Request())

    with TestClient(app) as client:
        for name in ("a", "b"):
            html = f'<div id="person">{name}</div>'
            assert client.get(f"/people/{name}").text == html
            html = f'<div class="frame">{name}<b>/request/{name}</b></div>'
            assert client.get(f"/request/{name}").text == html


# What raises an error


class Color(Enum):
    RED = "red"


DEFAULT = "".join(["def", "ault"])


@pytest.mark.parametrize(
    "function",
    [
        lambda x: p(x.upper()),
        lambda x: p(x + "a"),
        lambda x: p("a" + x),
        lambda x: p("a %s" % x),  # noqa: UP031
        lambda x: p(f"{x}"),
        lambda x: p(str(x)),
        lambda x: p(repr(x)),
        lambda x: p(t"{x!r}"),
        lambda x: p(t"{x!s}"),
        lambda x: p(t"{x:>10}"),
        lambda x: p(len(x)),
        lambda x: p(x[0]),
        lambda x: p(*x),
        lambda x: p(x == "a"),
        lambda x: p(x != "a"),
        lambda x: p(x > "a"),
        lambda x: p("a" in x),
        lambda x: p(x in ("a", "b")),
        lambda x: p({"a": "b"}.get(x, "c")),
        lambda x: p(int(x)),
        lambda x: p(sorted([x, "a"])[0]),
        lambda x: p("a" if hasattr(x, "upper") else "b"),
        lambda x: p(attrgetter("title")(x)()),
        lambda x: setattr(x, "a", 1) or p(x),  # type: ignore[func-returns-value]
        lambda x: p(cache(lambda y: y)(x)),
        lambda x: p(style={x: "a"}),  # type: ignore[misc]
        lambda x: div(p(x).text),
        lambda x: div(p(x).to_string()),
        lambda x: div(p(title=x).to_html()),
        lambda x: div(p(title=x)._format_attributes(is_html=True)),
        lambda x: div(p(title=x).aliased_attrs["title"]),
        lambda x: div(Safe(p(x).to_html())),
        lambda x: div(CustomHtml(x)),
        lambda x: div(format_element(x)),
        lambda x: div(style(x)),
        lambda x: H2(x, anchor=True),
        lambda x: Pairs(items=[(x, "a")]),
        lambda x: Link("a", to=x),
    ],
)
def test_looking_at_the_value_raises(function: Callable[[Any], BaseElement]) -> None:
    assert "x" in re.findall(r"'x'|parameter x", get_error(function, "a"))[0]


def test_match_raises() -> None:
    def function(x: str) -> BaseElement:
        match x:
            case "a":
                return p("a")
            case _:
                return p(x)

    assert "'x'" in get_error(function, "b")


def test_error_says_what_to_do() -> None:
    def Row(id: int, role: str) -> BaseElement:
        return tr(td("Admin" if role == "admin" else role), id=f"row-{id}")

    assert get_error(Row, 1, "a") == (
        "test_error_says_what_to_do.<locals>.Row() is pre-rendered, so it can only "
        "place the value of 'role' in the HTML, but it uses __eq__ of the str. "
        "Do this outside and pass the result as a parameter."
    )


def is_default(x: Any) -> Any:
    return "-" if x is DEFAULT else x


def format_number(x: Any) -> Any:
    try:
        return Decimal(x)
    except TypeError, ValueError:
        return "-"


class Holder:
    __slots__ = ("get", "value")

    def __init__(self, value: Any) -> None:
        self.value = value
        self.get = lambda: value

    def is_default(self) -> bool:
        return self.value is DEFAULT


@pytest.mark.parametrize(
    "function",
    [
        lambda x: p("-" if x is DEFAULT else x),
        lambda x: p(is_default(x)),
        lambda x: p(*map(is_default, [x])),
        lambda x: p(Holder(x).is_default()),
        lambda x: p(is_default([[x]])),
        lambda x: p(is_default({"a": iter([x])})),
        lambda x: p(is_default(Holder(x).get)),
        lambda x: p(is_default(div(x))),
        lambda x: p("a" if type(x) is str and x == "admin" else "b"),
        lambda x: p("a" if type(x) in (str, int) else "b"),
        lambda x: p("a" if issubclass(x.__class__, str) else "b"),
        lambda x: p(id(x)),
        lambda x: p(*["a" for y in [x] if y is DEFAULT]),
        lambda x: p(*("a" for y in [x] if y is DEFAULT)),
        lambda x: p(format_number(x)),
    ],
)
def test_what_a_slot_cannot_see_raises(
    function: Callable[[Any], BaseElement],
) -> None:
    get_error(function, "a")


def test_error_cannot_be_hidden() -> None:
    def function(x: Any) -> BaseElement:
        with suppress(TypeError):
            x.upper()
        return p("a")

    get_error(function, "a")

    class Hides(Component[Any, Any]):
        @override
        def render(self) -> BaseElement:
            return div("a")

    def swallow(x: Any) -> BaseElement:
        try:
            x.upper()
        except TypeError:
            raise ValueError("other") from None
        return Hides()

    get_error(swallow, "a")


def test_is_without_a_parameter_is_fine() -> None:
    def is_red(color: Color) -> bool:
        return color is Color.RED

    red = is_red(Color.RED)
    same(lambda x: p(x, "red" if is_red(Color.RED) else red), "a")


LANGUAGE = ContextVar("LANGUAGE", default="en")


@pytest.mark.parametrize(
    "function",
    [
        lambda x: p(x, LANGUAGE.get()),
        lambda x: p(x, time.time()),
        lambda x: p(x, str(date.today())),
        lambda x: p(x, datetime.now().year),
        lambda x: p(x, random.random()),  # noqa: S311
        lambda x: p(x, random.choice("ab")),  # noqa: S311
        lambda x: p(x, str(uuid.uuid4())),
    ],
)
def test_what_changes_raises(function: Callable[[Any], BaseElement]) -> None:
    assert "would never change again" in get_error(function, "a")


def test_different_second_run_raises() -> None:
    counter = iter(range(10))
    assert "something else" in get_error(lambda x: p(x, next(counter)), "a")


@pytest.mark.parametrize(
    ("value", "advice"),
    [
        (Color.RED, "Pass str(x)"),
        (Decimal(1), "Pass str(x)"),
        ({"a": 1}, "Pass str(x)"),
        ([b("a")], "Blank(*x)"),
        ((b(y) for y in "ab"), "Blank(*x)"),
        (t"a {b('b')}", "Blank(x)"),
    ],
)
def test_values_which_are_not_supported(value: Any, advice: str) -> None:
    with pytest.raises(TypeError, match="'x' has to be str") as info:
        prerender(lambda x: p(x))(value)
    assert advice in str(info.value)


def test_elements_are_not_looked_at() -> None:
    get_error(lambda x: p("a" if x else "b"), b("a"))
    get_error(lambda x: p(x.children), b("a"))
    get_error(lambda x: p(title=x), b("a"))
    get_error(lambda x: TableRow(x), prerender(lambda: td("a"))())
    same(lambda x: TableRow(x), td("a"))
    same(lambda x: TableRow(x), b("a"))


def test_functions_which_are_not_supported() -> None:
    async def coroutine() -> None: ...

    def generator() -> Any:
        yield

    async def async_generator() -> Any:
        yield

    functions: list[Any] = [coroutine, generator, async_generator]
    for function in functions:
        with pytest.raises(TypeError, match="async or a generator"):
            prerender(function)
    with pytest.raises(TypeError, match="not a function"):
        prerender(Card)
    with pytest.raises(TypeError, match=r"\*children"):
        prerender(lambda *children: p(*children))
    with pytest.raises(TypeError, match=r"\*\*attrs"):
        prerender(lambda **attrs: p(**attrs))
    assert "Blank(text)" in get_error(lambda x: x, "a")


def test_exception_in_the_first_run_is_not_remembered() -> None:
    errors = [ValueError("failed")]

    def function(x: Any) -> BaseElement:
        if errors:
            raise errors.pop()
        return p(x)

    prerendered = prerender(function)
    with pytest.raises(ValueError, match="failed"):
        prerendered("a").to_html()
    assert prerendered("a").to_html() == "<p>a</p>"


def test_profiler_is_restored() -> None:
    calls = []

    def profiler(*args: Any) -> None:
        calls.append(args)

    previous = sys.getprofile()
    sys.setprofile(profiler)
    try:
        prerender(lambda x: p(x))("a").to_html()
        assert sys.getprofile() is profiler
    finally:
        sys.setprofile(previous)


def test_many_variants_are_rendered_normally() -> None:
    names = [f"x{index}" for index in range(8)]
    code = f"lambda {', '.join(names)}: p({', '.join(names)})"
    function = eval(code, {"p": p})  # noqa: S307
    prerendered = prerender(function)
    for number in range(256):
        values = [bool(number & 1 << index) for index in range(8)]
        assert prerendered(*values).to_html() == function(*values).to_html()
    for number in range(256):
        texts = [index if number & 1 << index else "a" for index in range(8)]
        assert prerendered(*texts).to_html() == function(*texts).to_html()


def test_threads() -> None:
    themes = [LightTheme(), DarkTheme()]

    def function(x: Any, flag: bool) -> BaseElement:
        return div(Themed(x), b("yes" if flag else "no", title=x))

    for _ in range(5):
        prerendered = prerender(function)

        def check(
            number: int, prerendered: Callable[..., BaseElement] = prerendered
        ) -> bool:
            x: Any = [f"<{number}>", number, "", None][number % 4]
            theme, flag = themes[number % 2], number % 3 == 0
            result = theme.use(div(prerendered(x, flag))).to_html()
            return result == theme.use(div(function(x, flag))).to_html()

        with ThreadPoolExecutor(8) as executor:
            assert all(executor.map(check, range(200)))


# The catalog


def catalog_card(title: Any, text: Any, url: Any, count: Any) -> BaseElement:
    return Card(
        H3(title),
        Paragraph(text, Link("Read more", to=url, external=False)),
        Box(
            Stack(
                Pairs(items=[("owner", title), ("open_tasks", count)]),
                Cluster(
                    ButtonPrimary("Join", hx_post=url),
                    ButtonLink("Detail", to=url, external=False),
                ),
            )
        ),
        InputField(label="Label", name="name", value=text),
        Table(TableHead("Name", title), TableRow(text, td(count, title=title))),
    )


def test_catalog() -> None:
    prerendered = prerender(catalog_card)
    rng = random.Random(0)  # noqa: S311
    texts = [text for text in TEXTS if text]
    for _ in range(200):
        title, text, url = (rng.choice(texts) for _ in range(3))
        for theme in (LightTheme(), DarkTheme()):
            expected = theme.use(div(catalog_card(title, text, url, 1))).to_html()
            result = theme.use(div(prerendered(title, text, url, 1))).to_html()
            assert result == expected


@pytest.mark.parametrize("name", BENCHMARKS)
def test_benchmarks_render_the_same_html(name: str) -> None:
    for _ in range(2):
        assert BENCHMARKS[name]().to_html() == ludic_cases.CASES[name]().to_html()


def test_code_block_without_a_slot_in_the_code() -> None:
    def function(x: Any) -> BaseElement:
        return div(CodeBlock("a = 1", language="python"), x)

    prerendered = prerender(function)
    for theme in (LightTheme(), DarkTheme()):
        expected = theme.use(div(function("a"))).to_html()
        assert theme.use(div(prerendered("a"))).to_html() == expected


# A comparison with random trees


type Tree = Callable[[list[Any]], Any]

ELEMENTS: list[Any] = [
    *(div, span, p, a, i, option, input, img, textarea, script, title, button, Blank),
    *(Block, Themed, Card, Box, Cluster, TableRow, Link, Paragraph, iframe),
]
NAMES = (
    *("id", "class_", "class", "classes", "title", "lang", "alt", "value", "type"),
    *("href", "hx_get", "hx_boost", "hx-get", "aria_label", "data_id", "hidden"),
    *("popover", "x-data", "custom_name", "download", "sandbox", "style", "selected"),
    *("dataset", "attrs"),
)


def random_part(rng: random.Random, is_attribute: bool) -> Tree:
    index, static = rng.randrange(3), rng.choice(VALUES)
    template = rng.randrange(3)
    match rng.randrange(6):
        case 0 | 1:
            return lambda values: values[index]
        case 2:
            other = rng.randrange(3)
            return lambda values: [
                t"a {values[index]}",
                t"{values[index]}{values[other]}",
                t"{static}{t'{values[other]}'}",
            ][template]
        case 3 if not is_attribute:
            return lambda values: values[index] or "-"
        case 4:
            return lambda values: "none" if values[index] is None else "some"
        case _:
            return lambda values: static


def get_dict(keys: list[str], parts: list[Tree]) -> Tree:
    return lambda values: {
        key: part(values) for key, part in zip(keys, parts, strict=True)
    }


def get_list(parts: list[Tree]) -> Tree:
    return lambda values: [part(values) for part in parts]


def random_tree(rng: random.Random, depth: int = 0) -> Tree:
    cls: Any = rng.choice(ELEMENTS)
    children = [
        random_tree(rng, depth + 1)
        if depth < 3 and rng.random() < 0.5
        else random_part(rng, False)
        for _ in range(rng.choice((0, 1, 1, 2, 3)))
    ]
    attrs: dict[str, Tree] = {}
    for name in rng.sample(NAMES, 0 if cls is Blank else rng.choice((0, 1, 2, 4))):
        parts = [random_part(rng, True) for _ in range(rng.randrange(3))]
        keys = rng.sample(("value", "class", "title", "a_b", "color"), len(parts))
        if name in ("dataset", "attrs", "style"):
            attrs[name] = get_dict(keys, parts)
        elif name == "classes" or rng.random() < 0.1:
            attrs[name] = get_list(parts)
        else:
            attrs[name] = random_part(rng, True)
    if cls is Link:
        attrs["to"] = random_part(rng, True)
        external = rng.random() < 0.5  # It would depend on the text of the URL
        attrs["external"] = lambda values: external
    is_dark = rng.random() < 0.05

    def build(values: list[Any]) -> Any:
        element = cls(
            *(child(values) for child in children),
            **{name: value(values) for name, value in attrs.items()},
        )
        return DarkTheme().use(element) if is_dark else element

    return build


def random_element(rng: random.Random) -> BaseElement:
    elements = [b("a"), Themed("b"), Blank("a", "<"), Block(Themed("c"))]
    return rng.choice([*elements, INNER("d", elements[1])])


INNER = prerender(lambda x, y: div(Themed(x), y, title=x))


def get_result(function: Callable[..., Any], values: list[Any], theme: Any) -> str:
    try:
        element = div(function(*values))
        return (theme.use(element) if theme else element).to_html()
    except Exception as error:
        return f"{type(error).__name__}: {error}"


@pytest.mark.parametrize("seed", range(400))
def test_random_trees(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311
    tree = random_tree(rng)

    def function(x: Any, y: Any, z: Any) -> Any:
        return tree([x, y, z])

    prerendered = prerender(function)
    themes = [None, LightTheme(), DarkTheme()]
    makers: list[Callable[[], Any]] = [
        lambda: rng.choice(VALUES),
        lambda: rng.choice(TEXTS),
        lambda: rng.choice(TEXTS),
        lambda: random_element(rng),
    ]
    for _ in range(30):
        state = rng.getstate()
        values = [rng.choice(makers)() for _ in range(3)]
        theme = rng.choice(themes)
        result = get_result(prerendered, values, theme)
        # Rendering an element can change it, so every tree needs its own.
        rng.setstate(state)
        values = [rng.choice(makers)() for _ in range(3)]
        theme = rng.choice(themes)
        if "is pre-rendered" in result:  # An element in an attribute
            assert any(isinstance(value, BaseElement) for value in values), result
        else:
            assert result == get_result(function, values, theme)


# The parts which run in a profiler, where coverage does not see them


def frame_of(x: Any) -> Any:
    return sys._getframe()


def test_find_unsafe() -> None:
    def nested(x: Any) -> Any:
        return lambda: [y for y in x if y is DEFAULT]

    def with_context(x: Any) -> Any:
        with suppress(ValueError):
            return x

    find = prerendering._find_unsafe
    assert (find(nested.__code__) or "").startswith("'is' on line ")
    assert (find(with_context.__code__) or "").startswith("'try' or 'with' on line ")
    assert (find((lambda x: type(x)).__code__) or "").startswith("type() on line ")
    assert find((lambda x: (x is None, x is not True, x is False)).__code__) is None
    assert find((lambda x, type: isinstance(x, type)).__code__) is None


def test_reaches_slot() -> None:
    trace = prerendering._Trace(prerendering._Function(lambda x: p(x)))
    slot: Any = prerendering._get_slot_class(str, "x")(trace, 0, str, True)
    inner = prerender(lambda x: p(x))

    def unset() -> Any:
        return later

    values = [
        *(slot, [slot], {"a": (slot,)}, {"a": slot}.items(), iter([[slot]])),
        *(div(b(slot)), div(id=slot), Holder(slot), partial(print, slot)),
        *(lambda: slot, Holder(slot).is_default, (y for y in [slot]), inner(slot)),
    ]
    for value in values:
        assert prerendering._reaches_slot([1, value])
    others = [1, "a", None, div("a"), Holder("a"), print, sys, str, frame_of, unset]
    assert not prerendering._reaches_slot([*others, others])
    assert prerendering._reaches_slot([[object() for _ in range(100_001)]])
    later = 1
    assert unset() == later


def test_watch() -> None:
    function = prerendering._Function(lambda x: p(x))

    def watch(event: str, code: Any, arg: Any, call: Callable[[Any], Any]) -> Any:
        """Give the first frame of the code to the profiler in a trace."""
        trace = prerendering._Trace(function)
        slot = prerendering._get_slot_class(str, "x")(trace, 0, str, True)
        frames: list[Any] = []

        def profiler(frame: Any, event: str, arg: Any) -> None:
            if event == "call" and frame.f_code is code.__code__:
                frames.append(frame)

        previous = sys.getprofile()
        sys.setprofile(profiler)
        try:
            with suppress(TypeError):
                call(slot)
        finally:
            sys.setprofile(previous)
        trace.watch(frames[0], event, arg)
        trace.watch(frames[0], event, arg)  # The first error stays
        return trace

    def get_error(code: Any, call: Callable[[Any], Any]) -> str:
        return str(watch("call", code, None, call).error or "")

    assert "is_default() uses 'is'" in get_error(is_default, is_default)
    assert "format_number() uses 'try'" in get_error(format_number, format_number)
    assert get_error(frame_of, frame_of) == ""
    assert get_error(is_default, lambda x: is_default("a")) == ""

    get_context: Any = vars(BaseElement)["context"].fget
    assert "reads the context" in get_error(get_context, lambda x: div().context)
    assert get_error(get_context, lambda x: DarkTheme().use(div())) == ""
    assert "styles of the" in get_error(from_loaded, lambda x: from_loaded())
    assert watch(
        "call", get_default_theme, None, lambda x: get_default_theme()
    ).uses_theme

    for changing in (time.time, datetime.now, LANGUAGE.get, random.random, os.urandom):
        trace = watch("c_call", frame_of, changing, frame_of)
        assert "would never change again" in str(trace.error)
    for constant in (datetime.fromisoformat, "a".upper, len):
        assert watch("c_call", frame_of, constant, frame_of).error is None
    assert watch("return", frame_of, None, frame_of).error is None
