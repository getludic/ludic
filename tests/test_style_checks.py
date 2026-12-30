"""Tests of the warnings about styles."""

import warnings
from collections.abc import Callable, Iterator
from decimal import Decimal
from functools import partial
from typing import Any, Literal, override

import pytest

from ludic.attrs import NoAttrs
from ludic.base import BaseElement
from ludic.catalog.layouts import Box
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.checks import StyleWarning, check_attributes
from ludic.components import Component
from ludic.html import body, div, head, html, style
from ludic.style_checks import _NEEDS_UNIT
from ludic.styles import from_components, from_loaded
from ludic.styles.types import CSSProperties, Size
from ludic.types import AnyChildren


@pytest.fixture(autouse=True)
def checks(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr("ludic.components.COMPONENT_REGISTRY", {})
    monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", [])
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def get_warnings(create: Callable[[], object]) -> list[warnings.WarningMessage]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        create()
    assert all(item.category is StyleWarning for item in caught)
    assert all(item.filename == __file__ for item in caught)
    return caught


def create_card(styles: Any) -> Any:
    namespace = {"styles": styles, "__module__": __name__}
    return type("Card", (Component,), namespace)


def get_attribute_messages(styles: Any) -> list[str]:
    return [str(item.message) for item in get_warnings(lambda: div(style=styles))]


def get_messages(styles: Any) -> list[str]:
    """Get the messages, which are the same for an element and for a component."""
    messages = [
        str(item.message).removeprefix("style: ")
        for item in get_warnings(lambda: style(styles))
    ]
    for card in (create_card(styles), create_card(style.use(lambda _: styles))):
        found = get_warnings(partial(from_components, card))
        assert [str(item.message) for item in found] == [
            f"Card.styles: {message}" for message in messages
        ]
    return messages


@pytest.mark.parametrize("name", [":hover", ":focus-visible", ":disabled", "::before"])
def test_state_inside_of_the_parent(name: str) -> None:
    message = (
        f"'{name}' inside of 'a' is for the elements in it, as in 'a {name}'. "
        f"Write '&{name}' for 'a' itself."
    )
    assert get_messages({"a": {name: {"top": 0}}}) == [message]
    assert get_messages({"a": {f"b, {name}": {"top": 0}}}) == [message]
    assert get_messages({("i", "a"): {("b", name): {"top": 0}}}) == [
        message.replace("'a'", "'i, a'").replace("'a :", "'i, a :")
    ]
    assert get_messages({"@media print": {"a": {name: {"top": 0}}}}) == [message]
    assert get_messages({"a": {"@media print": {name: {"top": 0}}}}) == [message]


def test_right_selectors() -> None:
    names = ("&:hover", "p:hover", ":focus-within", ":first-child", "* :hover", ":root")
    assert not get_messages({"a": {name: {"top": 0} for name in names}})
    assert not get_messages({":hover": {"top": 0}, "@media print": {":focus": {}}})


def test_declarations_without_a_selector() -> None:
    one = (
        "'color' has no selector, so it has no effect. "
        "Write {'.name': {'color': 'red'}}."
    )
    several = (
        "'color' and 'padding' have no selector, so they have no effect. "
        "Write {'.name': {'color': 'red', ...}}."
    )
    assert get_messages({"color": "red"}) == [one]
    # Only one warning, also if the values are wrong
    assert get_messages({"color": "red", "a": {"top": 0}, "padding": 10}) == [several]
    for name in ("@media print", "@supports (top: 0)", "@container x", "@layer x"):
        assert get_messages({name: {"color": "red"}}) == [one]
        assert get_messages({("a", name): {"color": "red"}}) == [one]
        assert get_messages({"@media print": {name: {"color": "red"}}}) == [one]
        assert not get_messages({"a": {name: {"color": "red"}}})
        assert not get_messages({"@scope (.a)": {name: {"color": "red"}}})
    for name in ("@font-face", "@page", "@scope (.a)", "@property --x"):
        assert not get_messages({name: {"color": "red"}})
    assert not get_messages({"color": None, "@layer a, b": "", ("a", "b"): "top: 0"})
    assert get_messages({"--x": "a: b"}) == [
        "'--x' has no selector, so it has no effect. Write {'.name': {'--x': 'a: b'}}."
    ]


@pytest.mark.parametrize("classes", ["card", "card wide", ["card", "wide"]])
def test_declarations_without_the_class_of_the_component(classes: Any) -> None:
    card = create_card({"color": "red"})
    card.classes = classes
    (item,) = get_warnings(lambda: from_components(card))
    assert str(item.message) == (
        "Card.styles: 'color' has no selector, so it has no effect. "
        "Write {'.card': {'color': 'red'}}."
    )


@pytest.mark.parametrize("key", [":hover", "&:hover", "@media print", "p"])
def test_rules_in_an_attribute(key: str) -> None:
    assert get_attribute_messages({"color": "red", key: {"color": "blue"}}) == [
        f"style: {key!r} got a dictionary, but an attribute cannot have rules. "
        "Write them in the styles of a component or in a style element."
    ]


@pytest.mark.parametrize(
    "create",
    [
        lambda card: html(head(style.load()), body()),
        lambda card: html(head(style.load(cache=True)), body()),
        lambda card: html(head(style.from_components(card)), body()),
        lambda card: html(head(style(from_components(card))), body()),
        lambda card: HtmlPage(Head(), Body()),
    ],
)
def test_styles_of_components_are_reported_once(create: Callable[[Any], Any]) -> None:
    card = create_card({"a": {"padding": 10}})
    (item,) = get_warnings(lambda: create(card).to_html())
    message = "padding=10 has no unit, so browsers skip it. Write '10px'."
    assert str(item.message) == f"Card.styles: {message}"


def test_cached_styles_are_not_reported_for_the_page() -> None:
    create_card({"a": {"padding": 10}})
    check_attributes(False)
    from_loaded(cache=True)
    check_attributes()
    assert not get_warnings(lambda: HtmlPage(Head(), Body()).to_html())


def test_dictionary_in_a_page_is_reported() -> None:
    styles: Any = {"a": {"padding": 10}}
    (item,) = get_warnings(lambda: html(head(style(styles)), body()).to_html())
    message = "padding=10 has no unit, so browsers skip it. Write '10px'."
    assert str(item.message) == f"style: {message}"


def test_two_dictionaries() -> None:
    wrong: Any = {"b": {"top": 0}}
    (item,) = get_warnings(lambda: style({"a": {"color": "red"}}, wrong))
    assert str(item.message) == (
        "style got two dictionaries and uses only the first. Join them."
    )


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("padding", 10, "padding=10 has no unit, so browsers skip it. Write '10px'."),
        ("margin_top", -1.5, "margin_top=-1.5 has no unit, so browsers skip it. "
         "Write '-1.5px'."),
        ("font-size", "16", "font-size='16' has no unit, so browsers skip it. "
         "Write '16px'."),
        ("top", Decimal("1.5"), "top=Decimal('1.5') has no unit, so browsers skip it. "
         "Write '1.5px'."),
        ("backgroundColor", "red", "'backgroundColor' is not a property of CSS, "
         "browsers skip it. Write 'background-color'."),
        ("WebkitLineClamp", 2, "'WebkitLineClamp' is not a property of CSS, "
         "browsers skip it. Write '-webkit-line-clamp'."),
        ("font-family", ["Arial", "sans-serif"], "font-family=['Arial', 'sans-serif'] "
         "is a list, so it has no effect. Write 'Arial, sans-serif'."),
        ("transition", ("top 1s",), "transition=('top 1s',) is a tuple, "
         "so it has no effect. Write 'top 1s'."),
    ],
)  # fmt: skip
def test_values_without_effect(key: str, value: Any, message: str) -> None:
    assert get_messages({"a": {key: value}}) == [message]
    assert get_messages({"a": {"@media print": {"b": {key: value}}}}) == [message]
    (item,) = get_warnings(lambda: div(style={key: value}))  # type: ignore[misc]
    assert str(item.message) == f"style: {message}"


def test_types_accept_only_zero_without_a_unit() -> None:
    more = {"flex-basis", "inset"}  # They accepted other numbers before
    names = {name for name in CSSProperties.__annotations__ if _NEEDS_UNIT.match(name)}
    for name in filter(_NEEDS_UNIT.fullmatch, names):
        if not name.startswith(tuple(more)):
            assert CSSProperties.__annotations__[name] == str | Literal[0], name


def test_values_that_only_styles_leave_out() -> None:
    assert get_messages({"a": {"opacity": Decimal("0.5"), "color": object}}) == [
        "opacity=Decimal('0.5') is left out. Write it as a number.",
        "color=<class 'object'> is left out. Write it as text.",
    ]
    assert not get_attribute_messages({"opacity": Decimal("0.5"), "color": object})


@pytest.mark.parametrize("key", [".a", "a", "a > b", ":root", "#x"])
def test_text_instead_of_a_dictionary(key: str) -> None:
    message = (
        f"{key!r} got the text 'color: red', so browsers skip it. "
        "Write a dictionary, such as {'color': 'red'}."
    )
    assert get_messages({key: "color: red"}) == [message]
    assert get_messages({"p": {key: "color: red"}}) == [message]


def test_right_values() -> None:
    zero = {"padding": 0, "margin": 0.0, "top": "0"}
    numbers = (
        "line-height z-index opacity flex flex-grow flex-shrink order font-weight zoom "
        "scale orphans widows tab-size column-count animation-iteration-count "
        "aspect-ratio grid-row grid-column grid-row-start grid-area fill-opacity "
        "stroke-width stroke-dashoffset stroke-miterlimit border-image-width columns "
        "border-image-slice font-size-adjust line-clamp x y r cx --x --myGap "
        "unknown-property max-lines"
    ).split()
    texts = {
        "width": "calc(100% - 2 * 1px)",
        "padding": "10px 5px",
        "margin": "0 auto",
        "height": t"{10}px",
        "font-size": Size(1, "rem"),
        "color": None,
        "top": False,
        "background": "url(data:image/png;base64,x)",
        "background-image": "url(https://example.com/a.png)",
        "content": "'a: b'",
        "filter": "progid:x",
        "--x": "a: b",
        "--list": ["a"],
        "-webkit-line-clamp": 2,
        "MARGIN": "1px",
        "src": "local('x'), url(x)",
    }
    for styles in (zero, dict.fromkeys(numbers, 2), texts):
        assert not get_messages({"a": styles})
        assert not get_attribute_messages(styles)


def test_attribute_of_a_component_is_reported_once() -> None:
    wrong: Any = {"padding": 10}
    (item,) = get_warnings(lambda: Box("x", style=wrong).to_html())
    assert str(item.message).startswith("style: padding=10 has no unit")


def test_place_of_the_warning() -> None:
    wrong: Any = {"a": {":hover": {"top": 0}}}

    class Card(Component[AnyChildren, NoAttrs]):
        styles = wrong

        @override
        def render(self) -> div:
            return div()

    class Child(Card):
        pass

    for cls in (Card, Child):
        (item,) = get_warnings(partial(from_components, cls, Card, Child))
        assert item.lineno == getattr(Card, "__firstlineno__", None)
        assert str(item.message).startswith("Card.styles: ")

    assert len(get_warnings(lambda: from_loaded(cache=True))) == 1
    assert not get_warnings(lambda: from_loaded(cache=True))


def test_no_warnings_when_the_checks_are_off() -> None:
    check_attributes(False)
    card = create_card({"a": {":hover": {}}})
    assert not get_warnings(lambda: from_components(card))
    assert not get_warnings(lambda: style({"a": {":hover": {}}}))
    assert not get_attribute_messages({"backgroundColor": "red"})


def test_styles_without_a_mapping_are_not_checked() -> None:
    assert not get_warnings(lambda: style("a { top: 0 }"))
    assert not get_warnings(lambda: style(lambda theme: {"a": {":hover": {}}}))


class _Broken:
    @override
    def __repr__(self) -> str:
        raise ValueError("No text")


@pytest.mark.parametrize("value", [_Broken(), [10**5000], [_Broken()]])
def test_value_without_a_text_does_not_stop_the_page(value: Any) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        styles: Any = {"p": {"color": value, "top": 0}}
        assert "top: 0" in style(styles).to_html()
        card = create_card(styles)
        assert from_components(card)
        attributes: Any = {"style": styles["p"]}
        assert div("a", **attributes)
