"""Lists, tuples and generators as children are replaced with their items."""

import itertools
from collections import UserList, deque, namedtuple
from collections.abc import Callable, Iterator
from copy import copy
from io import StringIO
from itertools import chain
from typing import Any, override

import pytest

import ludic.html as h
from ludic import Attrs, Blank, Component, ComponentStrict, GlobalAttrs, compiled
from ludic.catalog.layouts import Stack
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.format import PLAIN, process_template
from ludic.html import b, div, li, p, style, ul
from ludic.types import AnyChildren, Safe

anything: Any = h  # The type checkers report what is not in ``Nested``
Point = namedtuple("Point", "x y")


@pytest.mark.parametrize(
    "create",
    [
        lambda: [b("<"), "<", 1],
        lambda: (b("<"), "<", 1),
        lambda: (item for item in (b("<"), "<", 1)),
        lambda: [[b("<")], ("<", ((1,),))],
        lambda: t"{b('<')}{['<', 1]}",
        lambda: [t"{b('<')}{'<'}", 1],
        lambda: t"{t'{[b("<"), "<"]}'}{1}",
        lambda: deque([b("<"), "<", 1]),
        lambda: map(copy, [b("<"), "<", 1]),
        lambda: filter(None, [b("<"), None, "<", 1]),
        lambda: chain([b("<")], ["<", 1]),
        lambda: {b: b("<"), str: "<", int: 1}.values(),
        lambda: zip([b("<")], ["<"], [1], strict=True),
    ],
)
def test_items_are_children(create: Callable[[], Any]) -> None:
    expected = (b("<"), "<", 1)
    html = "<b>&lt;</b>&lt;1"
    element = div(create())
    assert element.children == expected
    assert element.to_html() == element.to_html() == f"<div>{html}</div>"
    assert div("a", create(), "b").to_html() == f"<div>a{html}b</div>"
    assert Blank(create()).to_html() == html
    assert Stack(create()).children == expected

    @compiled
    def fast(value: Any) -> div:
        return div(b("<"), value, *[value] if type(value) is list else [])

    value = create()
    again = html if type(value) is list else ""
    assert fast(value).to_html() == f"<div><b>&lt;</b>{html}{again}</div>"


class Pages:
    """An iterator of a user."""

    def __init__(self) -> None:
        self.items = ["a", "b"]

    def __iter__(self) -> Iterator[str]:
        return self

    def __next__(self) -> str:
        if not self.items:
            raise StopIteration
        return self.items.pop(0)


ITERATORS: dict[str, Callable[[], Any]] = {
    "accumulate": lambda: itertools.accumulate("ab", lambda _, item: item),
    "batched": lambda: itertools.batched("ab", 1, strict=True),
    "chain": lambda: itertools.chain("a", "b"),
    "combinations": lambda: itertools.combinations("ab", 2),
    "combinations_with_replacement": lambda: itertools.islice(
        itertools.combinations_with_replacement("ab", 2), 1, 2
    ),
    "compress": lambda: itertools.compress("axb", [1, 0, 1]),
    "dropwhile": lambda: itertools.dropwhile("x".__eq__, "xab"),
    "filterfalse": lambda: itertools.filterfalse("x".__eq__, "axb"),
    "groupby": lambda: ([x for x, _ in itertools.groupby("aab")]),
    "islice": lambda: itertools.islice("abc", 2),
    "pairwise": lambda: itertools.pairwise("ab"),
    "permutations": lambda: itertools.islice(itertools.permutations("ab"), 1),
    "product": lambda: itertools.product("a", "b"),
    "starmap": lambda: itertools.starmap(str.replace, [("x", "x", "a"), "bbb"]),
    "takewhile": lambda: itertools.takewhile("x".__ne__, "abx"),
    "zip_longest": lambda: itertools.zip_longest("a", "b"),
    "_tee": lambda: itertools.tee("ab")[0],
    "reversed list": lambda: reversed(["b", "a"]),
    "reversed tuple": lambda: reversed(("b", "a")),
    "reversed dict": lambda: reversed({"b": 1, "a": 2}),
    "reversed values": lambda: reversed({1: "b", 2: "a"}.values()),
    "reversed deque": lambda: reversed(deque("ba")),
    "iter list": lambda: iter(["a", "b"]),
    "iter tuple": lambda: iter(("a", "b")),
    "iter str": lambda: iter("ab"),
    "iter dict": lambda: iter({"a": 1, "b": 2}),
    "iter deque": lambda: iter(deque("ab")),
    "iter function": lambda: iter(iter("abx").__next__, "x"),
    "file": lambda: StringIO("ab"),
    "class": Pages,
}


@pytest.mark.parametrize("name", ITERATORS)
def test_every_iterator_renders_its_items(name: str) -> None:
    element = anything.p(ITERATORS[name]())
    assert element.to_html() == element.to_html() == "<p>ab</p>"
    assert anything.p(t"{ITERATORS[name]()}").to_html() == "<p>ab</p>"


def test_ranges_and_groups() -> None:
    assert anything.p(reversed(range(3)), iter(range(2))).to_html() == "<p>21001</p>"
    assert anything.p(itertools.groupby("aab")).to_html() == "<p>aaabb</p>"


def test_endless_iterators_stay_one_child() -> None:
    endless = {
        "count": itertools.count(),
        "cycle": itertools.cycle("a"),
        "repeat": itertools.repeat("a"),
    }
    for item in endless.values():
        assert anything.p(item).children == (item,)
    # New functions of itertools have to be added to one of the two.
    iterators = {
        name for name, item in vars(itertools).items() if hasattr(item, "__next__")
    }
    assert iterators - {"_grouper"} == {*endless} | {
        name for name in ITERATORS if name in iterators
    }


class Rows:
    """An iterator with a text of its own."""

    def __iter__(self) -> Iterator[str]:
        return self

    def __next__(self) -> str:
        return "endless"

    @override
    def __str__(self) -> str:
        return "3 rows"


def test_iterator_with_its_own_text_is_one_child() -> None:
    assert anything.p(Rows()).to_html() == "<p>3 rows</p>"


def test_remembered_types_do_not_grow_forever(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ludic.format._MAX_PLAIN", 0)
    cls = type("Text", (str,), {})
    assert p(cls("<")).to_html() == p(cls("<")).to_html() == "<p>&lt;</p>"
    assert cls not in PLAIN


def test_what_is_empty() -> None:
    assert ul([]).to_html() == ul(li(x) for x in "").to_html() == "<ul></ul>"
    assert not anything.ul([], [()])
    assert div(range(3)).to_html() == "<div>012</div>"


def test_place_of_a_list_in_other_children() -> None:
    rows = [li("a"), li("b")]
    assert ul(li("x"), rows, li("y")).children == (li("x"), *rows, li("y"))
    assert rows == [li("a"), li("b")]


@pytest.mark.parametrize(
    ("value", "html"),
    [
        (Point(1, "<"), "Point(x=1, y='&lt;')"),
        (UserList([1, 2]), "[1, 2]"),
        ({"a": 1}, "{'a': 1}"),
        ({1}, "{1}"),
        (b"ab", "b'ab'"),
        ("ab", "ab"),
        (Safe("<i>"), "<i>"),
    ],
)
def test_other_types_stay_one_child(value: Any, html: str) -> None:
    assert anything.p(value).children == (value,)
    assert anything.p(value).to_html() == f"<p>{html}</p>"


class Chart(ComponentStrict[list[int], str, Attrs]):
    @override
    def render(self) -> div:
        numbers, name = self.children
        return div(b(name), [p(number) for number in numbers])


def test_strict_component_keeps_lists() -> None:
    chart = Chart([1, 2], "x")
    assert chart.children == ([1, 2], "x")
    assert chart.to_html() == "<div><b>x</b><p>1</p><p>2</p></div>"

    strict: Any = Chart
    chart = strict((number for number in (1, 2)), "x")
    assert chart.children == ((1, 2), "x")
    assert chart.to_html() == chart.to_html() == Chart([1, 2], "x").to_html()

    # A t-string next to a list does not change it.
    assert strict([1, 2], t"{'x'}").children == ([1, 2], "x")


def test_components_of_the_catalog() -> None:
    assert len(TableRow("Ann", ["a", "b"]).children) == 3
    rows = [TableRow("a"), TableRow("b")]
    table: Any = Table
    expected = Table(TableHead("x"), *rows).to_html()
    assert table(TableHead("x"), rows).to_html() == expected
    assert table(TableHead("x"), (row for row in rows)).to_html() == expected


def test_component_that_passes_its_children() -> None:
    class Items(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> ul:
            return ul([li(child) for child in self.children])

    assert Items(["a", "b"], "c").to_html() == "<ul><li>a</li><li>b</li><li>c</li></ul>"


def test_attributes_and_styles_do_not_change() -> None:
    assert div(title=t"{[1, 2]}").to_html() == '<div title="[1, 2]"></div>'
    assert process_template(t"{[1, 2]}") == ([1, 2],)
    assert style(t"a {{ content: '{[1]}' }}").to_html().count("[1]") == 1
