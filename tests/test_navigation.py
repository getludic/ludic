"""Menus from dictionaries, with the current page marked."""

import re
from typing import Any

import pytest
from starlette.datastructures import URL

from ludic.catalog.navigation import NavHeader, Navigation, NavItem, NavSection

ADMIN = {"Dashboard": "/admin", "Orders": "/admin/orders", "Shop": "/"}


def get_marked(html: str) -> list[str]:
    return re.findall(r'aria-current="page"[^>]*>(.*?)</a>', html)


def test_dictionary_is_the_same_as_items() -> None:
    items = [NavItem("Dashboard", to="/admin"), NavItem("Shop", to="/")]
    links = {"Dashboard": "/admin", "Shop": "/"}
    assert Navigation(links, id="x").to_html() == Navigation(*items, id="x").to_html()
    assert "&lt;b&gt;" in Navigation({"<b>": "/"}).to_html()


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("/admin/orders", "Orders"),
        ("/admin/orders/", "Orders"),
        ("/admin/orders/10482?page=2#x", "Orders"),
        ("http://127.0.0.1:8000/admin/orders?q=/", "Orders"),
        (URL("https://a.b/admin/orders"), "Orders"),
        ("/admin/order", "Dashboard"),
        ("/admin", "Dashboard"),
        ("/administration", None),
        ("/", "Shop"),
        ("http://a.b", "Shop"),
        ("/products", None),
    ],
)
def test_the_longest_address_is_marked(url: object, expected: str | None) -> None:
    html = Navigation(ADMIN, current=url).to_html()
    assert get_marked(html) == ([expected] if expected else [])


def test_other_addresses() -> None:
    links = {
        "All": "/products",
        "Cups": "/products?kind=cups",
        "Our blog": "https://other.com/products",
        "This site": "https://a.b/kočky",
        "Down": "#products",
        "Write": "mailto:a@b.cz",
    }

    def mark(url: str) -> list[str]:
        return get_marked(Navigation(links, current=url).to_html())

    assert mark("https://a.b/products") == ["All"]
    assert mark("/products?page=2&kind=cups") == ["Cups"]
    assert mark("/products/7?kind=cups") == ["All"]
    assert mark("https://a.b/ko%C4%8Dky") == ["This site"]
    assert mark("/") == []


def test_a_place_on_a_page_is_not_the_page() -> None:
    links = {"Rooms": "/#rooms", "Home": "/", "Ask": "/ask", "Prices": "/ask#prices"}

    def mark(url: str) -> list[str]:
        return get_marked(Navigation(links, current=url).to_html())

    assert mark("https://a.b/") == ["Home"]
    assert mark("/#rooms") == ["Rooms"]
    assert mark("/#other") == ["Home"]
    assert mark("/ask") == mark("/ask/7#prices") == ["Ask"]
    assert mark("/ask#prices") == ["Prices"]
    del links["Home"]
    assert mark("/") == []


def test_items_and_sections() -> None:
    orders = NavItem("Orders", to="/orders")
    section = NavSection(NavHeader("Shop"), orders, NavItem("Cups", to="/cups"))
    menu = Navigation(NavItem("Home", to="/"), section, None, current="/orders/7")
    assert get_marked(menu.to_html()) == ["Orders"]
    assert menu.to_html() == menu.to_html()
    # The items can be shared by more pages
    assert get_marked(Navigation(section, current="/cups").to_html()) == ["Cups"]
    assert get_marked(Navigation(section).to_html()) == []


def test_without_the_current_page_nothing_changes() -> None:
    items: list[Any] = [NavItem("A", to="/a", active=True), NavItem("B", to="/b")]
    assert get_marked(Navigation(*items).to_html()) == ["A"]
    assert get_marked(Navigation(*items, current=None).to_html()) == ["A"]


def test_an_address_that_cannot_be_read_is_not_the_current_one() -> None:
    wrong = "http://[x"
    menu: Any = {"Home": "/", "Wrong": wrong}
    assert get_marked(Navigation(menu, current=wrong).to_html()) == []
    assert get_marked(Navigation(menu, current="/").to_html()) == ["Home"]


def test_an_item_needs_an_address() -> None:
    create: Any = NavItem
    for html in (
        lambda: create("Home", href="/").to_html(),
        lambda: Navigation(create("Home"), current="/").to_html(),
    ):
        with pytest.raises(TypeError, match=r'such as NavItem\("Home", to="/"\)'):
            html()
