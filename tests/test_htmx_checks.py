"""Warnings about elements that need htmx in a page that cannot do it."""

import sys
import warnings
from collections.abc import Iterator
from typing import Any, cast, override

import pytest

import ludic.html as h
from ludic import Component, NoAttrs
from ludic.base import BaseElement
from ludic.catalog.forms import Form
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.checks import HtmxWarning, check_attributes
from ludic.styles.themes import DarkTheme
from ludic.types import JavaScript, NoChildren, Safe
from ludic.web import LudicApp

HTMX = "https://unpkg.com/htmx.org@2.0.11"
BUTTON = h.button("Delete", hx_delete="/1")
SEARCH = Form(h.input(name="q", aria_label="Search"), refresh=["results"])


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def get_warnings(page: BaseElement) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        page.to_html()
    assert all(item.category is HtmxWarning for item in caught)
    assert all(item.filename == __file__ for item in caught)
    return [str(item.message) for item in caught]


def get_page(*children: Any, **attrs: Any) -> HtmlPage:
    values: dict[str, Any] = {"title": "Books", "lang": "en", "load_styles": False}
    return HtmlPage(*children, **cast(Any, values | attrs))


def get_plain(*children: Any, head: Any = ()) -> h.html:
    viewport = h.meta(name="viewport", content="width=device-width")
    return h.html(
        h.head(h.title("Books"), viewport, *head), h.body(*children), lang="en"
    )


class DeleteButton(Component[NoChildren, NoAttrs]):
    @override
    def render(self) -> h.button:
        return h.button("Delete", hx_delete="/1")


def test_page_without_htmx() -> None:
    line = sys._getframe().f_lineno + 2
    with pytest.warns(HtmxWarning) as caught:
        HtmlPage(h.p("Hi"), DeleteButton(), title="Books", lang="en").to_html()
    [item] = caught
    assert (item.filename, item.lineno) == (__file__, line)
    assert str(item.message) == (
        "HtmlPage does not load htmx, so hx_delete of button does nothing. Set "
        "htmx_enabled=True, or False if that is on purpose."
    )
    assert get_warnings(get_plain(DeleteButton())) == [
        "html does not load htmx, so hx_delete of button does nothing. Add "
        "script(src='https://unpkg.com/htmx.org@2') to its head."
    ]
    [message] = get_warnings(get_page(SEARCH, h.div(id="results")))
    assert "so refresh=['results'] does nothing." in message


@pytest.mark.parametrize(
    "element",
    [
        h.div("More", hx_get="/more"),
        h.form(h.button("Send"), hx_post="/send"),
        h.select(h.option("A"), hx_get="/a", aria_label="A"),
        h.input(hx_get="/a", hx_trigger="keyup delay:1s", aria_label="A"),
        h.a("More", hx_get="/more"),
    ],
)
def test_what_does_nothing_without_htmx(element: Any) -> None:
    assert len(get_warnings(get_page(element))) == 1
    assert len(get_warnings(get_plain(element))) == 1
    assert get_warnings(get_page(element, htmx_enabled=True)) == []


@pytest.mark.parametrize(
    "element",
    [
        # These work without htmx too, so a component can be in both kinds of pages
        h.a("More", href="/more", hx_get="/more"),
        h.form(h.button("Send"), hx_post="/send", action="/send", method="post"),
        h.form(h.button("Send", hx_post="/send"), method="post"),
        h.form(h.input(name="q", hx_get="/q", aria_label="Search")),
        h.div("12 orders", hx_get="/count", hx_trigger="every 5s"),
        h.div("Chart", hx_get="/chart", hx_trigger="load"),
        h.div(hx_boost=True, hx_target="#a", hx_headers={"X-A": "1"}),
        h.p("hx-get", title="hx-get"),
        # Any of these scripts can be or load htmx
        h.div(BUTTON, h.script(src="/static/app.js")),
        h.div(BUTTON, h.script(src="/static/app.js", type="module")),
        h.div(BUTTON, h.script("import('/static/x.js')", type="module")),
        h.div(BUTTON, Safe(f'<script src="{HTMX}"></script>')),
        h.div(BUTTON, h.script(src="/static/htmx.min.js")),
    ],
)
def test_no_false_alarm_without_htmx(element: Any) -> None:
    assert get_warnings(get_page(element)) == []
    assert get_warnings(get_plain(element)) == []


def test_ways_to_load_htmx() -> None:
    assert get_warnings(get_page(BUTTON, htmx_version="2.0.11")) == []
    assert get_warnings(get_page(BUTTON, htmx_path="/static/x.js")) == []
    assert get_warnings(get_plain(BUTTON, head=[h.script(src=HTMX)])) == []
    head, body = Head(title="A"), Body(BUTTON, htmx_enabled=True)
    assert get_warnings(HtmlPage(head, body, lang="en")) == []


def test_page_without_htmx_on_purpose() -> None:
    assert get_warnings(get_page(BUTTON, SEARCH, h.p(id="results"))) != []
    page = get_page(BUTTON, SEARCH, h.p(id="results"), htmx_enabled=False)
    assert get_warnings(page) == []


def test_script_of_the_dark_theme_is_not_htmx() -> None:
    page = get_page(BUTTON, dark_theme=DarkTheme(), load_styles=True)
    with pytest.warns(HtmxWarning) as caught:
        assert "<script>" in page.to_html()
    assert len(caught) == 1

    from starlette.testclient import TestClient

    app = LudicApp()
    app.get("/")(lambda: page)
    with pytest.warns(HtmxWarning) as caught:
        text = TestClient(app).get("/").text
    assert '<script src="/_ludic/styles/' in text and len(caught) == 1


def test_fragment_is_not_a_page() -> None:
    for fragment in (BUTTON, SEARCH, h.body(BUTTON), h.div(SEARCH)):
        assert get_warnings(fragment) == []


def test_short_page_of_a_test() -> None:
    page = h.html(h.head(), h.body(BUTTON))
    assert get_warnings(page) == []


def test_id_that_is_not_in_the_page() -> None:
    form = Form(h.button("Send"), refresh=["result", "a.b", "count", "7"])
    page = get_page(form, h.p(id="results"), h.p(id="count"), htmx_enabled=True)
    assert get_warnings(page) == [
        f"HtmlPage has no element with id={id!r}, which is in Form(refresh=...)."
        for id in ("result", "a.b", "7")
    ]


@pytest.mark.parametrize(
    "ids",
    [["results"], ["user.name", "a:b", "7", "x-y_1č"], ["-1r", "-", "a,b", 'a"b']],
)
def test_ids_in_the_page(ids: list[str]) -> None:
    form = Form(h.button("Send"), refresh=ids)
    parts = [h.div(id=id) for id in ids]
    assert get_warnings(get_page(form, *parts, htmx_enabled=True)) == []
    assert get_warnings(get_page(h.div(form, *parts), htmx_enabled=True)) == []
    itself = Form(h.button("Send"), refresh=["form"], id="form")
    assert get_warnings(get_page(itself, htmx_enabled=True)) == []


@pytest.mark.parametrize(
    "element",
    [
        h.div(hx_get="/results", hx_trigger="load"),
        h.button("Show", hx_get="/results", hx_target="next div"),
        h.div(attrs={"sse-connect": "/events", "sse-swap": "message"}),
        h.script(src="/static/app.js"),
        h.script("document.body.append(results)"),
        Safe('<template><p id="results"></p></template>'),
        Safe("<div id=results></div>"),
    ],
)
def test_id_that_can_come_later(element: Any) -> None:
    assert get_warnings(get_page(SEARCH, element, htmx_enabled=True)) == []


@pytest.mark.parametrize(
    ("ids", "right"),
    [
        (["#results"], ["results"]),
        (["count", "#results"], ["count", "results"]),
        (["main #a"], ["a"]),
    ],
)
def test_selector_instead_of_an_id(ids: list[str], right: list[str]) -> None:
    with pytest.raises(ValueError) as error:
        Form(refresh=ids).to_html()
    assert str(error.value) == (
        f"Form(refresh=...) needs ids without '#': refresh={right}"
    )


@pytest.mark.parametrize(
    "code",
    [
        'const ids = "\\x";',
        'const ids = "a,b"; show(ids);',
        'const ids = "#missing";\nshow(ids);',
        'const ids = "#\\\\ffffff";',
        'const ids = "";',
        'const ids = "#a',
    ],
)
def test_own_script_with_the_same_start(code: str) -> None:
    """It is not from ``Form(refresh=...)``, and a check never breaks a page."""
    element = h.div(attrs={"hx-on::before-on-load": JavaScript(code)})
    assert get_warnings(get_page(element, htmx_enabled=True)) == []


def test_nothing_without_the_checks() -> None:
    check_attributes(False)
    assert get_warnings(get_page(BUTTON, SEARCH)) == []
    check_attributes()
    assert len(get_warnings(get_page(BUTTON, SEARCH))) == 1
