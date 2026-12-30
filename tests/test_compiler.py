"""Compiled functions must do the same as without the decorator, only faster."""

import copy
import inspect
import linecache
import os
import pickle
import random
import sys
import threading
import traceback
import warnings
import zipfile
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from importlib import import_module
from pathlib import Path
from types import FunctionType, SimpleNamespace
from typing import Any, cast, override

import pytest

from benchmarks import ludic_cases
from benchmarks.check_output import CustomHtml, Failing, random_value
from ludic import Blank, Block, Component, compiled
from ludic import html as elements
from ludic.catalog.buttons import ButtonPrimary
from ludic.compiler import _expand
from ludic.html import (
    a,
    b,
    br,
    button,
    div,
    i,
    img,
    input,
    li,
    option,
    p,
    script,
    table,
    td,
    tr,
    ul,
)
from ludic.styles.themes import (
    DarkTheme,
    LightTheme,
    get_default_theme,
    set_default_theme,
)
from ludic.types import Safe

HOSTILE = "\"><script>alert('&amp;')</script>%s{0}\\1"
VALUES: list[Any] = [
    *("", "text", "a & b", "&amp;", "\"q\" 'q'", "{}", "%s", "ž\x00\n", HOSTILE),
    *(None, True, False, 0, 1, -5, 10**30, 0.0, -0.0, 1.5, float("nan"), b"<"),
    *(Safe(""), Safe("<b>&</b>"), Safe(HOSTILE), ["<", "b"], {"color": "<"}, ...),
]


@pytest.fixture(autouse=True)
def raise_warnings() -> Iterator[None]:
    """A function that is not compiled would test nothing."""
    with warnings.catch_warnings():
        warnings.filterwarnings("error", ".* is not compiled")
        yield


@pytest.fixture(autouse=True)
def light_theme() -> Iterator[None]:
    """Other tests can leave another theme there."""
    theme = get_default_theme()
    set_default_theme(LightTheme())
    yield
    set_default_theme(theme)


def get_copy(function: Any) -> Any:
    code, scope = function.__code__, function.__globals__
    result = FunctionType(
        code, scope, function.__name__, function.__defaults__, function.__closure__
    )
    result.__kwdefaults__ = function.__kwdefaults__
    return result


def get_html(function: Callable[..., Any], *args: Any, **kwargs: Any) -> str:
    try:
        html: str = function(*args, **kwargs).to_html()
        return html
    except Exception as error:
        return repr(error)


def same(function: Any, *args: Any, **kwargs: Any) -> str:
    """Check that the HTML and the tree are the same."""
    fast = compiled(get_copy(function))
    html = get_html(function, *args, **kwargs)
    assert get_html(fast, *args, **kwargs) == html
    if html.startswith("<"):
        normal, element = function(*args, **kwargs), fast(*args, **kwargs)
        assert div(element, element).to_html() == f"<div>{html}{html}</div>"
        assert element.to_html() == element.to_html() == html
        assert repr(element) == repr(normal)
        assert element.to_html() == html
    return html


def load(path: Path, source: str) -> Any:
    path.write_text(source, "utf-8")
    scope: dict[str, Any] = {"__name__": path.stem}
    exec(compile(source, str(path), "exec"), scope)  # noqa: S102
    return SimpleNamespace(**scope)


# What can change between two calls


class User:
    name = "Ada"


user = User()
local = threading.local()
language: ContextVar[str] = ContextVar("language", default="en")


class Hello(Component[Any, Any]):
    classes = ["hello"]

    @override
    def render(self) -> div:
        return div(p("Hi ", user.name), b(local.language), *self.children)


@compiled
def Page(content: Any) -> div:
    return div(
        p(b("User: "), user.name, title=user.name),
        p(b("Language: "), local.language, lang=local.language),
        p(b("Context: "), language.get(), lang=language.get()),
        div(Hello(content), class_="content"),
    )


def get_page(name: str, lang: str, context: str, content: str) -> str:
    return (
        f'<div><p title="{name}"><b>User: </b>{name}</p>'
        f'<p lang="{lang}"><b>Language: </b>{lang}</p>'
        f'<p lang="{context}"><b>Context: </b>{context}</p>'
        f'<div class="content"><div class="hello"><p>Hi {name}</p><b>{lang}</b>'
        f"{content}</div></div></div>"
    )


def test_nothing_leaks_to_the_next_call(monkeypatch: pytest.MonkeyPatch) -> None:
    local.language = "en"
    assert Page("1").to_html() == get_page("Ada", "en", "en", "1")
    monkeypatch.setattr(user, "name", "Bob")
    assert Page("2").to_html() == get_page("Bob", "en", "en", "2")
    local.language = "cs"
    assert Page("3").to_html() == get_page("Bob", "cs", "en", "3")
    token = language.set("de")
    assert Page("4").to_html() == get_page("Bob", "cs", "de", "4")
    language.reset(token)
    assert Page("5").to_html() == get_page("Bob", "cs", "en", "5")


def test_threads_calling_a_new_function() -> None:
    count = 8
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        with ThreadPoolExecutor(count) as pool:
            for _ in range(20):
                barrier = threading.Barrier(count)

                def row(index: int, name: str) -> tr:
                    return tr(td(index), td(b("Name: "), name), id=f"row-{index}")

                fast = compiled(row)

                def run(
                    index: int, barrier: Any = barrier, fast: Any = fast
                ) -> list[str]:
                    barrier.wait()
                    return [fast(index, f"<{index}>").to_html() for _ in range(20)]

                for index, result in enumerate(pool.map(run, range(count))):
                    assert set(result) == {
                        f'<tr id="row-{index}"><td>{index}</td>'
                        f"<td><b>Name: </b>&lt;{index}&gt;</td></tr>"
                    }
    finally:
        sys.setswitchinterval(interval)


def test_threads_sharing_an_element() -> None:
    @compiled
    def item(text: Any) -> li:
        return li(b("a"), text, title="x")

    def use(element: Any, index: int, barrier: threading.Barrier) -> Any:
        barrier.wait()
        return element.to_html() if index % 2 else (element.children, element.attrs)

    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        with ThreadPoolExecutor(8) as pool:
            for text in ("<", b("c")) * 100:
                element, barrier = item(text), threading.Barrier(8)
                expected = li(b("a"), text, title="x").to_html()
                results = [
                    pool.submit(use, element, index, barrier) for index in range(8)
                ]
                values = [result.result() for result in results]
                assert set(values[1::2]) == {expected}
                assert all(value[0] is values[0][0] for value in values[::2])
                assert all(value[1] is values[0][1] for value in values[::2])
    finally:
        sys.setswitchinterval(interval)


def test_element_expanded_while_it_is_rendered() -> None:
    @compiled
    def item(text: Any) -> li:
        return li(b("a"), text)

    element = item("b")
    to_html = type(element).to_html
    assert _expand(_expand(element)) is element
    assert to_html(element) == "<li><b>a</b>b</li>"


# Values


def place(x: Any) -> div:
    return div(
        p("a", x),
        b(x, title="b"),
        p(t"a {x} b", t"{x!r:>5}{b(x)}", t"{'a'}"),
        p(f"<{x}>", t"{x}"),
        script(x, type="a"),
        p("&", Block(x), 1, True),
        ul(*(li("a", item) for item in (x, 1))),
        div(li("a"), *(x, t"{x}"), li(x)),
        ul(*(x, b("a"))),
    )


def place_in_attributes(x: Any) -> div:
    return div(
        a("text", href=x, class_="a", lang="x"),
        option("a", value=x, selected=x == 1),
        option("a", value="b", selected=x),
        img(src="a.png", alt=x),
        input(value=x, type="checkbox"),
        input(value=x, type=x),
        input(value="", type=x),
        div(style={"color": x}, classes=["a", x], class_="b"),
        div(dataset={"id": x}),
        div(attrs={"id": x}),
        div(id=x),
        div(id=x, title=x, hidden=not x),
        button("a", hx_get=x, hx_boost=x, aria_label="<", hx_vals=x),
        div(title="", hidden=False),
        div("a", hidden=False, hx_boost=True),
        div("a", classes=["a", "b"], style={"color": "red"}),
    )


def test_values() -> None:
    values = [*VALUES, *(random_value(random.Random(seed)) for seed in range(200))]  # noqa: S311
    for value in values:
        assert "<b" in same(place, value) or "Error" in same(place, value)
        same(place_in_attributes, value)


def place_in_conditions(x: Any) -> div:
    icon = img(src="a.png")
    active: Any = bool(x) and "active"
    return div(
        icon or "none",
        div(img(src="b.png") and p("Shown"), id="a"),
        ul(*x) or p("Nothing", id="b"),
        div(p("x"), hx_vals={"id": x}, style=cast(Any, {"max_width": x})),
        div(p("x"), draggable=bool(x), classes=["a", active]),
        div(p("x"), aria_expanded=bool(x), aria_pressed=False, aria_hidden=x),
    )


def test_elements_in_conditions_and_converted_attributes() -> None:
    function = get_copy(place_in_conditions)
    for x in ([], ["a", "<"]):
        html = same(function, x)
        assert html.count("<img") == 1
        assert ("Nothing" in html) is (not x)
        assert "max-width:" in html


def test_values_of_other_types() -> None:
    class Text(str):
        @override
        def __str__(self) -> str:
            return "<text>"

    class Number(int):
        @override
        def __str__(self) -> str:
            return "<number>"

    for value in (Text("a"), Number(1), CustomHtml("a"), Blank("<", b("a"))):
        same(place, value)
        same(place_in_attributes, value)


def test_simple_values_are_written_at_once() -> None:
    @compiled
    def item(x: Any) -> p:
        return p(b("<"), x, t" {x}")

    texts: dict[str, Any] = {
        **{"1.5": 1.5, "-0.0": -0.0, "1e+100": 1e100, "1e-07": 1e-7, "0.1": 0.1},
        **{"nan": float("nan"), "inf": float("inf"), "-inf": float("-inf")},
        **{
            "True": True,
            "False": False,
            "None": None,
            "None ": "None ",
            "-5": -5,
            "&lt;": "<",
        },
    }
    for text, value in texts.items():
        element: Any = item(value)
        text = "" if value is None else text
        html = f"<p><b>&lt;</b>{text} {text}</p>"
        assert element._state[2] == html
        assert element.to_html() == p(b("<"), value, t" {value}").to_html() == html


def test_subclasses_of_simple_types_are_rendered_as_usual() -> None:
    class Price(float):
        @override
        def __str__(self) -> str:
            return "<price>"

        @override
        def __format__(self, spec: str) -> str:
            return "<format>"

    @compiled
    def item(x: Any) -> p:
        return p(b("a"), x)

    element: Any = item(Price(1.5))
    assert element._state[2] is None
    assert element.to_html() == "<p><b>a</b>&lt;price&gt;</p>"


def test_too_long_integer_raises_when_it_is_rendered() -> None:
    @compiled
    def number(x: Any) -> p:
        return p(b("a"), x)

    element = number(10**5000)
    with pytest.raises(ValueError, match="integer string conversion"):
        element.to_html()
    assert element.children[1] == 10**5000


def test_random_values_in_random_sources(tmp_path: Path) -> None:
    """Set RANDOM_SOURCES to a higher number after changes of the compiler."""
    count = int(os.environ.get("RANDOM_SOURCES", "150"))
    start = int(os.environ.get("RANDOM_START", "0"))
    fast_count = 0
    for seed in range(start, start + count):
        source = SourceGenerator(seed).get_function()
        module = load(tmp_path / f"random_{seed}.py", source)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fast = compiled(get_copy(module.function))
        fast_count += hasattr(fast, "__skipped__")
        for index in range(3):
            results = []
            for function in (module.function, fast):
                log = Log(seed + index)
                module.function.__globals__["v"] = log
                results.append((get_html(function, log.shared), log.calls, log.shared))
            assert results[0] == results[1], source
    assert fast_count > count / 2


class Log:
    """Gives random values and remembers the order in which they are evaluated."""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.calls: list[int] = []
        self.shared: list[Any] = ["<shared>"]

    def __call__(self, index: int) -> Any:
        self.calls.append(index)
        rng = random.Random(self.seed * 1000 + index)  # noqa: S311
        if rng.random() < 0.02:
            raise KeyError(index)
        if rng.random() < 0.05:
            self.shared.append(index)
        special = [b("<", title="a"), Block("a"), CustomHtml("a"), Failing(), Safe("<")]
        value = rng.choice(special) if rng.random() < 0.2 else random_value(rng)
        return self.shared if rng.random() < 0.05 else value


class SourceGenerator:
    NAMES = ("div", "p", "b", "td", "ul", "a", "option", "script", "html", "h.i")
    VOID = ("br", "img", "input", "h.input")
    KEYS = (
        *("id", "class_", "classes", "style", "title", "value", "type", "href"),
        *("hidden", "selected", "hx_get", "aria_label", "dataset", "data_id", "lang"),
        *("hx_vals", "draggable", "aria_expanded"),
    )
    CONSTANTS = (
        *('"<a>"', '""', '"a & b"', "1", "-2", "1.5", "None", "True", "False"),
        *(
            '["a", "<", False]',
            '{"max_width": "1<"}',
            "b'<'",
            "...",
            "[]",
            '[1, ("<", [])]',
            '"checkbox"',
        ),
    )

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)  # noqa: S311
        self.count = 0

    def get_function(self) -> str:
        return (
            "from ludic.html import *\nfrom ludic import html as h\n"
            "from ludic.components import Block\n\n"
            f"def function(shared):\n    x = {self.get_element(3)}\n"
            f"    return div(x, {self.get_element(0)})\n"
        )

    def get_value(self) -> str:
        self.count += 1
        value = f"v({self.count})"
        forms = [value] * 5 + [
            *(f't"<{{{value}}}"', f'f"<{value}"', f't"{{{value}!r:>4}}{{v(0)}}"'),
            *("shared", f"({value} if v(0) else 1)", f"not {value}"),
        ]
        return self.rng.choice(forms)

    def get_child(self, depth: int) -> str:
        kind = self.rng.randrange(12)
        if kind < 2:
            return self.rng.choice(self.CONSTANTS)
        if kind < 5 or depth > 3:
            return self.get_value()
        element = self.get_element(depth + 1)
        if kind == 5:
            return f"*({element} for _ in range(2))"
        if kind == 6:
            return f"*({self.get_value()}, {element})"
        if kind == 7:
            return f't"a {{{element}}} & {{{self.get_value()}}}"'
        if kind == 8:
            return f"[{element}, {self.get_value()}]"
        if kind == 9:
            return f"(x for x in ({self.get_value()}, [{element}]))"
        return element

    def get_element(self, depth: int) -> str:
        is_void = self.rng.random() < 0.15
        name = self.rng.choice(self.VOID if is_void else (*self.NAMES, "Block"))
        count = 0 if is_void and self.rng.random() < 0.98 else self.rng.randrange(4)
        args = [self.get_child(depth) for _ in range(count)]
        for key in self.rng.sample(self.KEYS, self.rng.choice((0, 0, 1, 1, 2, 3))):
            is_constant = self.rng.random() < 0.5
            value = self.rng.choice(self.CONSTANTS) if is_constant else self.get_value()
            args.append(f"{key}={value}")
        if self.rng.random() < 0.05:
            args.append('**{"lang": "x"}')
        return f"{name}({', '.join(args)})"


# Elements


def make_row(name: Any, id: int = 1) -> tr:
    return tr(td(b("Name: "), name), td("static"), id=f"row-{id}")


def test_result_is_a_normal_element() -> None:
    fast = compiled(get_copy(make_row))
    normal = make_row("<")
    assert isinstance(fast("<"), tr)
    assert type(fast("<")).__name__ == "tr"
    assert fast("<").children == normal.children
    assert fast("<").attrs == {"id": "row-1"}
    assert type(fast("<").children[0]) is td
    assert fast("<") == normal
    assert normal == fast("<")
    assert fast("<") == fast("<")
    assert fast("<") != fast(">")
    assert fast("<") != "text"
    assert fast("<").text == normal.text
    assert len(fast("<")) == 2
    assert [*fast("<")] == [*normal]
    assert str(fast("<")) == fast("<").__html__() == normal.to_html()
    assert fast("<").to_string() == normal.to_string()
    with pytest.raises(TypeError, match="unhashable"):
        hash(fast("<"))
    element = fast("<")
    assert element.children is element.children
    assert type(element) is tr


def test_copies() -> None:
    fast = compiled(get_copy(make_row))
    results = [
        copy.copy(fast("<")),
        copy.deepcopy(fast("<")),
        pickle.loads(pickle.dumps(fast("<"))),  # noqa: S301
    ]
    for result in results:
        assert type(result) is tr
        assert result == make_row("<")
        assert result.to_html() == make_row("<").to_html()


def test_changing_the_element() -> None:
    fast: Any = compiled(get_copy(make_row))
    element = fast("a")
    element.attrs = {"id": "new"}
    assert element.to_html() == make_row("a").to_html().replace("row-1", "new")
    element = fast("a")
    element.children = ("<",)
    assert element.to_html() == '<tr id="row-1">&lt;</tr>'
    element = fast("a")
    element.attrs["id"] = "new"
    element.children[0].attrs["title"] = "b"
    assert element.to_html().startswith('<tr id="new"><td title="b">')
    assert fast("a").to_html() == make_row("a").to_html()


def test_constant_lists_are_not_shared() -> None:
    @compiled
    def item(x: Any) -> div:
        return div(b("a", classes=["c"]), x, classes=["d"])

    element: Any = item(1)
    element.attrs["classes"].append("new")
    element.children[0].attrs["classes"].append("new")
    assert element.to_html() == '<div class="d new"><b class="c new">a</b>1</div>'
    assert item(1).to_html() == '<div class="d"><b class="c">a</b>1</div>'


def test_value_changed_before_it_is_rendered() -> None:
    def item(x: Any) -> div:
        return div(b("a"), p(classes=x), title="b")

    fast = compiled(get_copy(item))
    for function in (item, fast):
        classes = ["a"]
        element = function(classes)
        classes.append("b")
        assert 'class="a b"' in element.to_html()


class Themed(Component[Any, Any]):
    @override
    def render(self) -> p:
        return p(self.theme.name, str(self.context.get("request")), *self.children)


def test_theme_and_context() -> None:
    @compiled
    def item(x: Any) -> div:
        return div(p("a", x), b(Themed("b")), title="c")

    def get_expected(theme: str, request: Any, x: str) -> str:
        return f'<div title="c"><p>a{x}</p><b><p>{theme}{request}b</p></b></div>'

    light, dark = LightTheme(), DarkTheme()
    assert item(1).to_html() == get_expected("light", None, "1")
    assert dark.use(item(1)).to_html() == get_expected("dark", None, "1")
    assert light.use(item(1)).to_html() == get_expected("light", None, "1")
    for wrapper in (Blank, Block, div):
        element: Any = dark.use(wrapper(item(Themed())))
        element.context["request"] = "r"
        expected = get_expected("dark", "r", "<p>darkr</p>")
        assert expected in element.to_html()
        assert expected in element.to_html()
    element = item(1)
    element.context = {"request": "r"}
    assert element.to_html() == get_expected("light", "r", "1")
    assert element.attrs == {"title": "c"}
    assert element.to_html() == get_expected("light", "r", "1")


# Functions


def test_arguments_and_signature() -> None:
    @compiled
    def item(x: int, /, y: str = "y", *args: Any, z: Any = [1], **attrs: Any) -> p:  # noqa: B006
        """Docs."""
        return p(b("a"), x, y, *args, z, a(y, **attrs))

    fast: Any = item
    line = fast.__code__.co_firstlineno + 3
    assert item(1).to_html() == "<p><b>a</b>1y1<a>y</a></p>"
    assert item(1, "<", 2, "3", z=4, href="/").to_html() == (
        '<p><b>a</b>1&lt;234<a href="/">&lt;</a></p>'
    )
    assert fast.__doc__ == "Docs."
    assert fast.__name__ == "item"
    assert [*inspect.signature(item).parameters] == ["x", "y", "args", "z", "attrs"]
    assert fast.__skipped__ == [f"line {line}: a: its attributes are unpacked"]
    with pytest.raises(TypeError, match="missing 1 required positional argument"):
        fast()


def test_closures_and_nested_functions() -> None:
    def outer(x: Any) -> Any:
        @compiled
        def item(y: Any) -> div:
            def inner(z: Any) -> li:
                return li(b("in"), x, y, z)

            return div(ul(*(inner(z) for z in range(2))), (lambda: p(b("l"), x))())

        def change(value: Any) -> None:
            nonlocal x
            x = value

        return item, change

    item, change = outer("x")
    expected = (
        "<div><ul><li><b>in</b>{0}y0</li><li><b>in</b>{0}y1</li></ul>"
        "<p><b>l</b>{0}</p></div>"
    )
    assert item("y").to_html() == expected.format("x")
    change("new")
    assert item("y").to_html() == expected.format("new")


def test_local_names() -> None:
    def local_name(b: Any) -> p:
        return p(b("text"), i("a", title="t"))

    def outer(p: Any) -> Any:
        def item(x: Any) -> div:
            return div(p(x), i("a"))

        return compiled(item)

    fast: Any = compiled(get_copy(local_name))
    assert fast(i).to_html() == '<p><i>text</i><i title="t">a</i></p>'
    assert "b: b is also a local name" in fast.__skipped__[0]
    assert outer(ul)(1).to_html() == "<div><ul>1</ul><i>a</i></div>"


def test_names_that_mean_something_else_later(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = load(
        tmp_path / "rebound.py",
        "from ludic.html import b, div, i, p\nfrom ludic import html, compiled\n\n"
        "def change():\n    global b\n    b = i\n    return '!'\n\n"
        "@compiled\ndef item(x):\n    return div(p('a'), html.u(x), b('b'))\n\n"
        "@compiled\ndef changing():\n    return div(b(change()), b('c'), p('a'))\n",
    )
    scope = module.item.__globals__
    expected = "<div><p>a</p><u>1</u><b>b</b></div>"
    assert module.item(1).to_html() == expected
    assert module.changing().to_html() == "<div><b>!</b><i>c</i><p>a</p></div>"
    assert module.item(1).to_html() == expected.replace("b>", "i>")
    scope["b"] = b
    assert module.item(1).to_html() == expected
    scope["p"] = lambda text: f"<{text}>"
    assert module.item(1).to_html() == expected.replace("<p>a</p>", "&lt;a&gt;")
    scope["p"] = p
    monkeypatch.setattr(elements, "u", elements.s)
    assert module.item(1).to_html() == expected.replace("u>", "s>")
    del scope["div"]
    with pytest.raises(NameError, match="'div' is not defined"):
        module.item(1)


def test_order_of_evaluation() -> None:
    log: list[Any] = []

    class Value:
        def __init__(self, name: str) -> None:
            self.name = name

        @override
        def __format__(self, spec: str) -> str:
            log.append(f"format {self.name}")
            return self.name

        @override
        def __str__(self) -> str:
            return self.name

    def text(name: str) -> str:
        log.append(name)
        return name

    def v(name: str) -> Any:
        log.append(name)
        return Value(name)

    def item() -> div:
        return div(
            p(t"{v('1')} {v('2'):>3}", title=text("3")),
            b(*[v("4")], t"{v('5')}", id=text("6")),
            lang=text("7"),
        )

    html = item().to_html()
    expected = log.copy()
    log.clear()
    assert compiled(item)().to_html() == html
    assert log == expected
    assert expected.index("format 2") > expected.index("3")
    assert expected.index("format 2") < expected.index("4")


def test_errors_have_the_same_lines() -> None:
    def item(kind: Any) -> div:
        return div(
            p("a", title="b"),
            p(
                b("a"),
                kind["name"],
            ),
            *(
                b("a", kind["items"][index])
                for index in range(2)
            ),
            title=kind["title"].upper(),
        )  # fmt: skip

    fast = compiled(get_copy(item))
    values: list[dict[str, Any]] = [
        {},
        {"name": 1},
        {"name": 1, "items": ["a"]},
        {"name": 1, "items": "ab"},
        {"name": 1, "items": "ab", "title": 1},
    ]
    for value in values:
        errors = []
        for function in (item, fast):
            with pytest.raises((LookupError, AttributeError)) as info:
                function(value)
            trace = traceback.extract_tb(info.value.__traceback__)[1:]
            errors.append(
                [(t.filename, t.lineno, t.colno, t.line, t.name) for t in trace]
            )
        assert errors[0] == errors[1]
        assert errors[0][0][0] == __file__


class PersonRow(Component[Any, Any]):
    classes = ["person"]

    def __init__(self, *children: Any, **attrs: Any) -> None:
        super().__init__(*children, **attrs)
        self.__private = "<private>"

    @override
    @compiled
    def render(self) -> tr:
        return tr(
            td(b("Name: "), self.attrs["name"]),
            td(*self.children, self.__private),
            td(super().theme.name, class_="theme"),
        )


def test_method() -> None:
    expected = (
        '<tr class="person"><td><b>Name: </b>&lt;a&gt;</td>'
        '<td>1&lt;private&gt;</td><td class="theme">{}</td></tr>'
    )
    render: Any = PersonRow.render
    assert render.__skipped__ == []
    assert PersonRow(1, name="<a>").to_html() == expected.format("light")
    page = DarkTheme().use(table(PersonRow(1, name="<a>")))
    assert page.to_html() == f"<table>{expected.format('dark')}</table>"


# What is not compiled


def test_skipped() -> None:
    @compiled
    def item(x: Any, **attrs: Any) -> div:
        return div(
            p("a", title="b"),
            p(x, **attrs),
            p(*x, title=x),
            CustomHtml("a"),
            ButtonPrimary("a"),
            elements.style({"a": {"color": "red"}}),
            br(x),
        )

    function: Any = item
    line = function.__code__.co_firstlineno + 2
    assert function.__skipped__ == [
        f"line {line + 2}: p: its attributes are unpacked",
        f"line {line + 3}: p: it has only unpacked children and an attribute with "
        "a value",
        f"line {line + 4}: CustomHtml: it is not an element of ludic.html",
        f"line {line + 5}: ButtonPrimary: it is not an element of ludic.html",
        f"line {line + 6}: elements.style: it has its own to_html()",
        f"line {line + 7}: br: it cannot have children",
    ]


def test_wrong_constants() -> None:
    def item(x: Any) -> div:
        wrong = b("a", style=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
        return div(p("a", title="b"), p(wrong, x), x)

    fast: Any = compiled(get_copy(item))
    assert get_html(fast, 1) == get_html(item, 1)


def get_warning(function: Any) -> str:
    with pytest.warns(UserWarning, match="is not compiled") as records:
        assert compiled(function) is function
    assert records[0].filename == __file__
    return str(records[0].message)


def test_warning_when_nothing_is_compiled() -> None:
    def item(x: Any, **attrs: Any) -> Any:
        return Block(p(x, **attrs))

    line = item.__code__.co_firstlineno + 1
    name = "test_warning_when_nothing_is_compiled.<locals>"
    assert get_warning(item) == (
        f"{name}.item is not compiled: "
        "it has no element of ludic.html with constants or nested elements\n"
        f"  line {line}: Block: it is not an element of ludic.html\n"
        f"  line {line}: p: its attributes are unpacked"
    )
    assert "p>" in item(1).to_html()
    assert not hasattr(item, "__skipped__")

    def small(x: Any) -> p:
        return p(x)

    assert "no element of ludic.html" in get_warning(small)
    assert "not a function defined in Python" in get_warning(len)
    assert "not written with def" in get_warning(lambda x: p(b("a"), x))


def test_missing_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = "from ludic.html import *\ndef item(x): return div(p('a'), x)\n"
    scope: dict[str, Any] = {}
    exec(source, scope)  # noqa: S102
    assert "source is not available" in get_warning(scope["item"])
    assert scope["item"]("<").to_html() == "<div><p>a</p>&lt;</div>"

    # The source in a zip file is available.
    with zipfile.ZipFile(tmp_path / "app.zip", "w") as file:
        file.writestr("zipped_module.py", source)
    monkeypatch.syspath_prepend(tmp_path / "app.zip")
    module: Any = import_module("zipped_module")
    assert compiled(module.item)("<").to_html() == "<div><p>a</p>&lt;</div>"
    assert module.item.__skipped__ == []


def test_source_changed_after_the_import(tmp_path: Path) -> None:
    source = "from ludic.html import *\ndef item(x):\n    return div(p('a'), x)\n"
    path = tmp_path / "changed.py"
    module = load(path, source)
    linecache.getlines(str(path))
    path.write_text(source.replace("'a'", "'another'"))
    assert "its source is not the code that runs" in get_warning(module.item)
    path.write_text(source.replace("item", "other"))
    assert "source is not available" in get_warning(module.item)
    path.write_text("def (")
    assert "invalid syntax" in get_warning(module.item)
    assert module.item("<").to_html() == "<div><p>a</p>&lt;</div>"


def test_constants_that_look_like_the_markers(tmp_path: Path) -> None:
    source = "from ludic.html import *\ndef item(x): return div('ludic.compiler:0', x)"
    module = load(tmp_path / "markers.py", source)
    assert "is not compiled" in get_warning(module.item)
    assert module.item(1).to_html() == "<div>ludic.compiler:01</div>"


@pytest.mark.parametrize("name", ludic_cases.CASES)
def test_benchmarks(name: str) -> None:
    function = ludic_cases.CASES[name]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fast = compiled(get_copy(function))
    is_compiled = name not in ("catalog", "page")
    assert hasattr(fast, "__skipped__") is is_compiled
    assert fast().to_html() == function().to_html()


def test_rendering_does_not_change_the_classes() -> None:
    classes = ["shared"]

    class Stored(Component[Any, Any]):
        classes = ["stored"]

        @override
        def render(self) -> Any:
            return self.children[0]

    @compiled
    def constant(text: str) -> div:
        return div(b(text), classes=["constant"])

    @compiled
    def shared(text: str) -> div:
        return div(b(text), classes=classes)

    for function, name in ((constant, "constant"), (shared, "shared")):
        element = function("x")
        page = Stored(element)
        for _ in range(3):
            assert page.to_html() == f'<div class="{name} stored"><b>x</b></div>'
        assert element.to_html() == f'<div class="{name}"><b>x</b></div>'
    assert classes == ["shared"]


def test_inherited_context_does_not_stay_on_elements() -> None:
    barrier = threading.Barrier(1)

    class Waiting(Themed):
        @override
        def render(self) -> p:
            barrier.wait(timeout=10)
            return super().render()

    @compiled
    def item(x: Any) -> div:
        return div(b("a"), x, title="c")

    def render(theme: Any, request: str, shared: Any) -> str:
        page = theme.use(div(shared))
        page.context["request"] = request
        return str(page.to_html())

    shared = item(Waiting())
    alone = '<div title="c"><b>a</b><p>lightNone</p></div>'
    assert shared.to_html() == alone
    assert "<p>darkr</p>" in render(DarkTheme(), "r", shared)
    assert shared.to_html() == div(shared).to_html()[5:-6] == alone
    assert shared.context == {}

    barrier = threading.Barrier(2)
    with ThreadPoolExecutor(2) as pool:
        dark = pool.submit(render, DarkTheme(), "1", shared)
        light = pool.submit(render, LightTheme(), "2", shared)
        assert "<p>dark1</p>" in dark.result()
        assert "<p>light2</p>" in light.result()


def test_context_set_while_rendering_is_inherited() -> None:
    @compiled
    def item(x: Any) -> div:
        return div(b("a"), x, title="c")

    class SetsContext(Component[Any, Any]):
        @override
        def render(self) -> div:
            self.context["request"] = "r"
            return item(Themed())

    expected = '<div title="c"><b>a</b><p>{}r</p></div>'
    assert SetsContext().to_html() == expected.format("light")
    assert div(SetsContext()).to_html() == f"<div>{expected.format('light')}</div>"
    assert DarkTheme().use(SetsContext()).to_html() == expected.format("dark")


def test_context_set_in_render_does_not_stay() -> None:
    @compiled
    def item(x: Any) -> div:
        return div(b("a"), x, title="c")

    class SetsContext(Component[Any, Any]):
        @override
        def render(self) -> div:
            if request := next(requests):
                self.context["request"] = request
            return item(Themed())

    shared = item(SetsContext())
    for _ in range(2):
        requests = iter(["r", None])
        assert "<p>lightr</p>" in shared.to_html()
        assert "<p>lightNone</p>" in shared.to_html()
