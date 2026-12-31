"""Components that show data take a dictionary, or a list of pairs, as a child."""

from collections.abc import Callable
from typing import Any

import pytest

from ludic.catalog.items import Key, Pairs, Value
from ludic.catalog.navigation import NavHeader, Navigation, NavItem, NavSection
from ludic.catalog.tabs import Tab, Tabs
from ludic.html import b, p

DATA = {"first_name": "/a", "Kids' area": "/b"}
CREATE: list[tuple[Any, list[Any]]] = [
    (Pairs, [Key("First Name"), Value("/a"), Key("Kids' area"), Value("/b")]),
    (Navigation, [NavItem("first_name", to="/a"), NavItem("Kids' area", to="/b")]),
    (Tabs, [Tab("/a", label="first_name"), Tab("/b", label="Kids' area")]),
]


@pytest.mark.parametrize(("component", "nodes"), CREATE)
def test_all_forms_of_data_are_the_same(component: Any, nodes: list[Any]) -> None:
    expected = component(*nodes, id="x").to_html()
    pairs = list(DATA.items())
    for data in (
        DATA,
        DATA.items(),
        pairs,
        tuple(pairs),
        iter(pairs),
        [None, *pairs],
        [list(pair) for pair in pairs],
        nodes,
        iter(nodes),
        [None, nodes],
        [tuple(nodes)],
        [nodes[0], *nodes[1:-1], nodes[-1]],
    ):
        element = component(data, id="x")
        assert element.to_html() == expected
        assert element.to_html() == expected
    assert component(dict(pairs[:1]), None, pairs[1:], id="x").to_html() == expected
    empty: Any
    for empty in ({}, [], [None], iter(())):
        assert component(empty).to_html() == component().to_html()


def test_values() -> None:
    data: Any = {"Link": b("x"), 2024: 5, "None": None}
    assert Pairs(data).to_html() == (
        "<dl><dt>Link</dt><dd><b>x</b></dd><dt>2024</dt><dd>5</dd>"
        "<dt>None</dt><dd></dd></dl>"
    )
    assert "<p>1</p><p>2</p>" in Tabs({"A": [p("1"), p("2")]}).to_html()
    assert "&lt;b&gt;" in Tabs({"<b>": "x"}).to_html()
    assert 'href="/orders/7"' in Navigation([("Order", t"/orders/{7}")]).to_html()


@pytest.mark.parametrize("component", [Pairs, Navigation, Tabs])
@pytest.mark.parametrize(
    ("data", "found"),
    [
        (["Home", "/"], "one str"),
        (("Home", "/"), "one str"),
        ([{"Home": "/"}], "one dict"),
        ([("Home", "/", 1)], "one tuple with 3 items"),
        ([1], "one int"),
    ],
)
def test_wrong_shapes(component: Any, data: Any, found: str) -> None:
    with pytest.raises(TypeError) as error:
        component(data)
    assert str(error.value).startswith(
        f"{component.__name__}() needs a dictionary or a list of pairs, such as "
        f"{component.__name__}({{"
    )
    assert f"but there is {found} in the list" in str(error.value)


@pytest.mark.parametrize(
    "create",
    [
        lambda: Navigation({"Shop": {"Cups": "/cups"}}),  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
        lambda: Navigation({"Shop": None}),  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
        lambda: Navigation({"Shop": NavItem("Cups", to="/")}),  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
    ],
)
def test_addresses_of_a_menu(create: Callable[[], Any]) -> None:
    with pytest.raises(TypeError, match="needs an address for 'Shop'"):
        create()


def test_pairs_next_to_elements() -> None:
    items: list[Any] = [NavItem("A", to="/a"), ("B", "/b")]
    assert Navigation(items).to_html() == Navigation({"A": "/a", "B": "/b"}).to_html()


def test_sections_stay() -> None:
    section = NavSection(NavHeader("Shop"), NavItem("Cups", to="/cups"))
    menu = Navigation([("Home", "/")], section, current="/cups")
    assert menu.to_html().count('aria-current="page"') == 1


def test_pairs_show_a_text_as_before() -> None:
    texts: Any = ["Nothing ", "<yet>"]
    assert Pairs(texts[0]).to_html() == "<dl>Nothing </dl>"
    assert Pairs(*texts).to_html() == "<dl>Nothing &lt;yet&gt;</dl>"
    html = Pairs(texts[0], {"Name": "Ann"}).to_html()
    assert html == "<dl>Nothing <dt>Name</dt><dd>Ann</dd></dl>"


@pytest.mark.parametrize("component", [Navigation, Tabs])
def test_a_text_is_no_data(component: Any) -> None:
    with pytest.raises(TypeError) as error:
        component("Home")
    name = component.__name__
    assert str(error.value).startswith(f"{name}() needs a dictionary or a list of ")
    assert str(error.value).endswith("but it got the text 'Home'.")
    # Such as ``is_admin and {...}``, or a line between two elements
    assert component("").to_html().replace("\n", "") == component().to_html()


def test_a_tab_needs_a_label() -> None:
    for wrong in (b("x"), 5, False):
        with pytest.raises(TypeError, match=r"without a label. Write Tabs\(\{"):
            Tabs(wrong).to_html()  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
