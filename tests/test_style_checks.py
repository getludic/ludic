"""Tests of the warnings about styles."""

import warnings
from collections.abc import Callable, Iterator
from functools import partial
from typing import Any, override

import pytest

from ludic.attrs import NoAttrs
from ludic.base import BaseElement
from ludic.checks import check_attributes
from ludic.components import Component
from ludic.html import div, style
from ludic.style_checks import StyleWarning
from ludic.styles import from_components, from_loaded
from ludic.types import AnyChildren


@pytest.fixture(autouse=True)
def checks(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr("ludic.components.COMPONENT_REGISTRY", {})
    monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", {})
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


def test_styles_without_a_mapping_are_not_checked() -> None:
    assert not get_warnings(lambda: style("a { top: 0 }"))
    assert not get_warnings(lambda: style(lambda theme: {"a": {":hover": {}}}))
