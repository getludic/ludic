from typing import Any, override

import pytest

from ludic.attrs import Attrs, GlobalAttrs, NoAttrs
from ludic.catalog.forms import InputField
from ludic.catalog.headers import H1
from ludic.catalog.lists import List
from ludic.catalog.navigation import NavItem
from ludic.components import _MAX_CACHED_CLASSES, Component, _format_classes
from ludic.html import div, span, title
from ludic.types import AnyChildren, NoChildren, Safe


class ClassesComponentAttrs(Attrs):
    class_: str


class ClassesComponent(Component[AnyChildren, ClassesComponentAttrs]):
    classes = ["class-a"]

    @override
    def render(self) -> div:
        return div(*self.children, classes=["class-b"], **self.attrs)


def test_component_classes() -> None:
    assert ClassesComponent(
        div("content", class_="class-f"), class_="class-c class-d"
    ).to_html() == (
        '<div class="class-b class-a class-c class-d">'
            '<div class="class-f">content</div>'
        '</div>'
    )  # fmt: skip


def test_component_classes_as_a_string() -> None:
    class Card(Component[AnyChildren, GlobalAttrs]):
        classes = "card large"

        @override
        def render(self) -> div:
            return div(*self.children, **self.attrs)

    class Page(Component[AnyChildren, GlobalAttrs]):
        classes = ["page"]

        @override
        def render(self) -> Card:
            return Card(*self.children, **self.attrs)

    assert Card("a").to_html() == '<div class="card large">a</div>'
    assert Page("a").to_html() == '<div class="page card large">a</div>'
    root: Any = {"classes": "own"}
    assert Card("a", **root).to_html() == '<div class="own card large">a</div>'
    assert root == {"classes": "own"}


class Broken(Component[NoChildren, NoAttrs]):
    @override
    def render(self) -> div:
        raise ValueError("broken component")


class BrokenWithNote(Component[NoChildren, NoAttrs]):
    @override
    def render(self) -> div:
        error = ValueError("broken component")
        error.add_note("a note from the application")
        raise error


class Wrapper(Component[AnyChildren, NoAttrs]):
    @override
    def render(self) -> div:
        return div(*self.children)


class Layout(Component[AnyChildren, NoAttrs]):
    @override
    def render(self) -> Wrapper:
        return Wrapper(span(*self.children))


@pytest.mark.parametrize("own", ["card large", ["card", False, None, "large"], None])
@pytest.mark.parametrize("given", [{}, {"classes": None}, {"classes": ["a", False]}])
def test_every_way_to_write_classes(own: Any, given: dict[str, Any]) -> None:
    class Card(Component[str, GlobalAttrs]):
        classes = own

        @override
        def render(self) -> div:
            return div(**given)

    names = [*(["a"] if given.get("classes") else []), *(["card large"] if own else [])]
    expected = f'<div class="{" ".join(names)}"></div>' if names else "<div></div>"
    assert Card().to_html() == expected
    assert Card().to_html() == expected  # The lists are not changed


def test_equal_classes_of_other_types_are_escaped_differently() -> None:
    class Card(Component[str, GlobalAttrs]):
        @override
        def render(self) -> div:
            return div()

    text = "a&b"
    for name in (text, Safe(text), text, Safe(text)):
        Card.classes = [name]
        escaped = "a&b" if type(name) is Safe else "a&amp;b"
        assert Card().to_html() == f'<div class="{escaped}"></div>'


def test_long_classes_are_not_kept_in_memory() -> None:
    class Card(Component[str, GlobalAttrs]):
        @override
        def render(self) -> div:
            return div()

    # The space between the classes counts too
    for length, kept in (
        (_MAX_CACHED_CLASSES, 1),
        (_MAX_CACHED_CLASSES + 1, 0),
        (50_000, 0),
    ):
        _format_classes.cache_clear()
        Card.classes = ["a&b", "x" * (length - 4)]
        expected = f'<div class="a&amp;b {"x" * (length - 4)}"></div>'
        assert Card().to_html() == expected
        assert Card().to_html() == expected
        assert _format_classes.cache_info().currsize == kept


def test_child_changes_the_attributes_of_its_parent() -> None:
    attrs: GlobalAttrs = {}
    parent = div()
    parent.attrs = attrs

    class Child(Component[NoChildren, NoAttrs]):
        @override
        def render(self) -> span:
            attrs["id"] = "late"
            return span()

    class Card(Component[NoChildren, NoAttrs]):
        classes = ["card"]

        @override
        def render(self) -> div:
            return parent

    parent.children = (Child(),)
    assert Card().to_html() == '<div class="card"><span></span></div>'
    assert Card().to_html() == '<div id="late" class="card"><span></span></div>'


def test_render_error_notes_component_path() -> None:
    with pytest.raises(ValueError, match="broken component") as exc_info:
        Layout(Broken()).to_html()

    assert exc_info.value.__notes__ == ["While rendering: Layout > Wrapper > Broken"]


def test_render_error_keeps_other_notes() -> None:
    with pytest.raises(ValueError) as exc_info:
        Wrapper(BrokenWithNote()).to_html()

    assert exc_info.value.__notes__ == [
        "a note from the application",
        "While rendering: Wrapper > BrokenWithNote",
    ]


def test_render_error_in_element_notes_component_path() -> None:
    invalid: Any = {"on click": "x"}

    with pytest.raises(ValueError, match="attribute name") as exc_info:
        Wrapper(div("content", attrs=invalid)).to_html()

    assert exc_info.value.__notes__ == ["While rendering: Wrapper"]


def test_render_without_error_adds_no_note() -> None:
    assert Layout("content").to_html() == "<div><span>content</span></div>"


@pytest.mark.parametrize("key", ["hx_on_click", "hx-on:click"])
def test_attrs_for_passes_events(key: str) -> None:
    attrs: dict[str, Any] = {key: "x"}
    name = key.replace("_", "-")
    for component in (H1("x", **attrs), InputField(name="x", **attrs)):
        assert component.to_html().count(f'{name}="x"') == 1


@pytest.mark.parametrize("key", ["data_item_id", "data-item-id"])
def test_attrs_for_passes_data_attributes_like_dataset(key: str) -> None:
    attrs: dict[str, Any] = {key: 1}
    dataset: dict[str, Any] = {"dataset": {"item-id": 1}}
    components: list[tuple[Any, dict[str, str]]] = [
        (H1, {}),
        (NavItem, {"to": "/"}),
        (List, {}),
        (InputField, {"name": "x"}),
    ]
    for component, others in components:
        expected = component(**dataset, **others).to_html()
        html = component(**attrs, **others).to_html()
        assert html.count('data-item-id="1"') == 1
        assert sorted(html) == sorted(expected)  # Only the order differs

    # The attributes of the element do not contain ``dataset``
    assert Layout("x", **attrs).attrs_for(title) == {}
