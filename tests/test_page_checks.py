"""Tests of the warnings about pages that do not work for everybody."""

import sys
import warnings
from _thread import start_new_thread
from collections.abc import Callable, Iterator
from copy import deepcopy
from queue import Queue
from typing import Annotated, Any, cast, override

import pytest

import ludic.html as h
from ludic import Attrs, Blank, Component, NoAttrs, compiled
from ludic.base import BaseElement
from ludic.catalog.forms import (
    ChoiceField,
    FieldMeta,
    Form,
    InputField,
    Option,
    SelectField,
    TextAreaField,
    create_fields,
)
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.tables import ColumnMeta, Table, create_rows
from ludic.catalog.tabs import Tab, Tabs
from ludic.checks import (
    AccessibilityWarning,
    UnknownAttributeWarning,
    check_attributes,
)
from ludic.types import AnyChildren, Safe
from ludic.web import LudicApp

VIEWPORT = h.meta(name="viewport", content="width=device-width")


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def get_page(*children: AnyChildren) -> h.html:
    return h.html(h.head(), h.body(*children), lang="en")


def get_warnings(create: Callable[[], BaseElement]) -> list[warnings.WarningMessage]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        create().to_html()
    assert all(item.category is AccessibilityWarning for item in caught)
    assert all(item.filename == __file__ for item in caught)
    return caught


class Search(Component[AnyChildren, NoAttrs]):
    @override
    def render(self) -> h.form:
        return h.form(h.input(name="q"))


class RowAttrs(Attrs):
    is_active: Annotated[bool, ColumnMeta(kind=FieldMeta(kind="checkbox", label=None))]


class PersonAttrs(Attrs):
    name: Annotated[str, FieldMeta(label=None)]


def test_place_and_repair() -> None:
    line = sys._getframe().f_lineno + 2
    with pytest.warns(AccessibilityWarning) as caught:
        get_page(h.input(name="q"), InputField(name="q")).to_html()
    assert [(item.filename, item.lineno) for item in caught] == [(__file__, line)] * 2
    assert [str(item.message) for item in caught] == [
        "input with name='q' has no label, so screen readers do not say what to fill "
        "in. Put it in a label(...), or set aria_label='...'.",
        "InputField with name='q' has no label, so screen readers do not say what to "
        "fill in. Set label='...', or aria_label='...' if the label should not be "
        "visible.",
    ]


def test_place_in_a_component() -> None:
    (warning,) = get_warnings(lambda: get_page(Search()))
    assert warning.lineno == Search.render.__code__.co_firstlineno + 2


@pytest.mark.parametrize(
    "create",
    [
        lambda: h.input(),
        lambda: h.input(type="checkbox", name="x", value="1"),
        lambda: h.input(name="x", id="x"),
        lambda: h.div(h.label("Other", for_="y"), h.input(id="x")),
        lambda: h.select(h.option("1")),
        lambda: h.textarea("Text"),
        lambda: SelectField(Option("1", value="1"), name="x"),
        lambda: TextAreaField(name="x"),
        lambda: h.input(aria_label="", title="", placeholder=""),
        lambda: h.p(t"Text {h.input()}"),
        lambda: Safe("<p>Not closed <br/>") and h.input(),
        # The second one has the same tag, but it has a label
        lambda: Blank(h.input(name="a"), h.label("A", h.input(name="a"))),
    ],
)
def test_field_without_a_name(create: Callable[[], Any]) -> None:
    assert len(get_warnings(lambda: get_page(create()))) == 1


@pytest.mark.parametrize(
    "create",
    [
        lambda: h.label("Name", h.input()),
        lambda: h.div(h.input(id="x"), h.label("Name", for_="x")),
        lambda: h.div(h.input(id="x"), Safe('<label for="x">Name</label>')),
        lambda: h.div(Safe("<label>Name "), h.input(), Safe("</label>")),
        lambda: h.input(aria_label="Name"),
        lambda: h.input(aria_labelledby="x"),
        lambda: h.input(title="Name"),
        lambda: h.input(placeholder="Name"),
        lambda: h.input(attrs={":aria-label": "name"}),
        lambda: h.input(attrs={"x-bind": "field"}),
        lambda: h.input(type="hidden"),
        lambda: h.input(type="submit"),
        lambda: h.input(type="image", alt="Search"),
        lambda: h.input(aria_hidden="true"),
        lambda: h.input(tabindex=-1),
        lambda: h.div(h.input(), hidden=True),
        lambda: h.div(h.input(), style={"display": "none"}),
        lambda: h.template(h.input()),
        lambda: Safe("<my-field><input></my-field>"),
        lambda: Safe("<input>"),
        # Nobody knows which one of them is from the element
        lambda: h.div(Safe("<input>"), h.input()),
        lambda: InputField(name="x", label="Name"),
        lambda: ChoiceField(name="x", choices=[("a", "A")]),
        lambda: Tabs(Tab("A", label="A"), Tab("B", label="B")),
        lambda: Form(*create_fields({"name": "x"}, spec=PersonAttrs)),
        lambda: Table(*create_rows([RowAttrs(is_active=True)], spec=RowAttrs)),
        lambda: h.button("x"),
    ],
)
def test_no_false_alarm(create: Callable[[], Any]) -> None:
    assert get_warnings(lambda: get_page(create())) == []


def get_htmx_warnings(*children: AnyChildren, version: str, **head: Any) -> list[str]:
    page = HtmlPage(
        Head(load_styles=False, **head), Body(*children, htmx_version=version)
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UnknownAttributeWarning)
        page.to_html()
    return [str(item.message) for item in caught]


@pytest.mark.parametrize(
    ("element", "name", "advice"),
    [
        (h.div(hx_disable=True), "hx-disable", "hx_ignore"),
        (h.button(hx_disabled_elt="this"), "hx-disabled-elt", "hx_disable"),
    ],
)
def test_what_htmx_4_ignores(element: AnyChildren, name: str, advice: str) -> None:
    (message,) = get_htmx_warnings(element, version="4.0.2")
    assert f"HtmlPage loads htmx 4, which ignores {name!r} here." in message
    assert advice in message
    assert not get_htmx_warnings(element, version="2.0.11")
    compat = h.script(src="https://unpkg.com/htmx.org@4/dist/ext/htmx-2-compat.js")
    assert not get_htmx_warnings(element, compat, version="4.0.2")


@pytest.mark.parametrize(
    "element",
    [
        h.button(hx_post="/", hx_target="this", hx_confirm="Sure?", hx_vals={"a": 1}),
        h.div(hx_confirm="Sure?", attrs={"hx-confirm:inherited": "Sure?"}),
        h.div(hx_disable=True, hx_ignore=True),
        h.button(hx_get="/", hx_disable="this", hx_on_my_event="x"),
        Form(refresh=["results"], method="get"),
    ],
)
def test_what_works_in_htmx_4(element: AnyChildren) -> None:
    assert not get_htmx_warnings(element, version="4.0.2")


def test_fragments_are_not_checked() -> None:
    assert get_warnings(lambda: h.div(h.input(), InputField(name="x"))) == []
    assert get_warnings(lambda: h.body(h.input())) == []


def test_page_without_lang(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ludic.page_checks.IS_PYTEST", False)
    message = "Set the language of its text, for example lang='en'."
    (warning,) = get_warnings(lambda: h.html(h.head(VIEWPORT), h.body()))
    assert str(warning.message).startswith("html has no lang,")
    assert str(warning.message).endswith(message)
    (warning,) = get_warnings(lambda: HtmlPage(Head(), Body()))
    assert str(warning.message).startswith("HtmlPage has no lang,")

    assert get_warnings(lambda: HtmlPage(Head(), Body(), lang="cs")) == []
    whole = {"title": "A", "htmx_version": "2", "viewport": None, "lang": "cs"}
    assert get_warnings(lambda: HtmlPage("x", **cast(Any, whole))) == []
    (warning,) = get_warnings(lambda: HtmlPage("x", title="A"))
    assert str(warning.message).startswith("HtmlPage has no lang,")
    # An empty one says that the language is not known
    assert get_warnings(lambda: HtmlPage(Head(), Body(), lang="")) == []


def test_page_without_lang_in_pytest(monkeypatch: pytest.MonkeyPatch) -> None:
    """Short pages of tests are silent, a page with a title of its own is not."""
    # It is False if a program imports Ludic and then calls ``pytest.main()``
    monkeypatch.setattr("ludic.page_checks.IS_PYTEST", True)
    drawing = h.svg(Safe("<title>Drawing</title>"))
    for page in (
        lambda: h.html(h.head(), h.body("x")),
        lambda: h.html(h.head(h.title("")), h.body(drawing)),
        lambda: HtmlPage(Head(), Body("x")),
        lambda: HtmlPage(Head(title="People"), Body(), lang="en"),
    ):
        assert get_warnings(page) == []
    for page in (
        lambda: h.html(h.head(h.title("People"), VIEWPORT), h.body()),
        lambda: HtmlPage(Head(title="People"), Body()),
    ):
        (warning,) = get_warnings(page)
        assert "has no lang," in str(warning.message)
    # A field without a label is reported in both.
    assert len(get_warnings(lambda: h.html(h.head(), h.body(h.input())))) == 1


def test_page_without_viewport(monkeypatch: pytest.MonkeyPatch) -> None:
    class Page(Component[str, NoAttrs]):
        @override
        def render(self) -> h.html:
            return h.html(h.head(h.title("People")), h.body(*self.children), lang="en")

    class PageWithoutIt(Component[str, NoAttrs]):
        @override
        def render(self) -> HtmlPage:
            return HtmlPage(Head(viewport=None), Body(*self.children), lang="en")

    for is_pytest in (True, False):
        monkeypatch.setattr("ludic.page_checks.IS_PYTEST", is_pytest)
        (warning,) = get_warnings(lambda: Page("x"))
        assert str(warning.message) == (
            "html has no viewport, so phones show the page in a small size. Add "
            "meta(name='viewport', content='width=device-width, initial-scale=1') "
            "to its head."
        )
        assert warning.category is AccessibilityWarning
        assert warning.filename == __file__

    # Short pages of tests are silent
    monkeypatch.setattr("ludic.page_checks.IS_PYTEST", True)
    assert get_warnings(lambda: h.html(h.head(), h.body("x"), lang="en")) == []

    monkeypatch.setattr("ludic.page_checks.IS_PYTEST", False)
    # Type checkers do not accept them in ``html``, but they work
    heads: list[Any] = [Head(), Head(viewport=None)]
    viewport = Safe("<META content=x NAME=Viewport>")
    for page in (
        lambda: h.html(h.head(VIEWPORT), h.body(), lang="en"),
        lambda: h.html(h.head(viewport), h.body(), lang="en"),
        lambda: h.html(heads[0], h.body(), lang="en"),
        # Somebody left it out
        lambda: h.html(heads[1], h.body(), lang="en"),
        lambda: HtmlPage(Head(viewport=""), Body(), lang="en"),
        lambda: PageWithoutIt("x"),
    ):
        assert get_warnings(page) == []


def test_page_in_a_page_is_checked_once() -> None:
    assert len(get_warnings(lambda: get_page(get_page(h.input())))) == 1
    # Only the outer page is a whole page
    assert get_warnings(lambda: get_page(h.html(h.head(), h.body()))) == []


def test_element_without_a_place_is_not_reported() -> None:
    created: Queue[BaseElement] = Queue()

    class Field(h.input):
        def __init__(self) -> None:
            super().__init__(name="x")
            created.put(self)

    # A new thread calls the class itself, so there is no code of the user to show
    start_new_thread(Field, ())
    field = created.get(timeout=10)
    assert get_warnings(lambda: get_page(field)) == []


def test_a_place_is_reported_once() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("default")
        for _ in range(3):
            get_page(h.input()).to_html()
    assert len(caught) == 1


def test_error_in_a_page_does_not_break_the_next_one() -> None:
    class Broken(Component[AnyChildren, NoAttrs]):
        @override
        def render(self) -> h.div:
            raise ValueError

    with pytest.raises(ValueError):
        get_page(h.input(), Broken()).to_html()
    assert get_warnings(lambda: h.div(h.input())) == []
    assert len(get_warnings(lambda: get_page(h.input()))) == 1


def test_off_changes_nothing() -> None:
    def create() -> h.html:
        fields = h.input(name="x"), h.textarea("x")
        return h.html(h.head(h.title("People"), VIEWPORT), h.body(*fields))

    with pytest.warns(AccessibilityWarning):
        expected = create().to_html()
    checked = create()
    assert deepcopy(checked) == checked

    check_attributes(False)
    assert h.html.to_html is h.input.to_html is BaseElement.to_html
    assert get_warnings(create) == []
    assert create().to_html() == checked.to_html() == expected
    LudicApp(debug=True)
    assert len(get_warnings(create)) == 3


def test_compiled_elements_are_compiled_with_the_checks() -> None:
    def field(name: str) -> h.div:
        return h.div(h.input(name="x"), name)

    function: Any = compiled(field)
    assert function.__skipped__ == []
    assert function("a").to_html() == field("a").to_html()
