"""``style.from_components`` brings the styles that the classes of a component need."""

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path
from pkgutil import iter_modules
from typing import Any, ClassVar, override

import pytest

import ludic.catalog
from ludic import Component, NoAttrs
from ludic.base import BaseElement
from ludic.catalog.buttons import Button, ButtonLink, ButtonPrimary
from ludic.catalog.forms import ChoiceField, Form, FormField
from ludic.catalog.layouts import Band, Box, Hero, Stack
from ludic.catalog.tables import Table
from ludic.components import COMPONENT_REGISTRY
from ludic.html import div, style
from ludic.styles import from_components
from ludic.styles.themes import DarkTheme, LightTheme, Theme
from ludic.types import AnyChildren

MODULES = [module.name for module in iter_modules(ludic.catalog.__path__)]
THEMES: list[Theme] = [
    *(LightTheme(), DarkTheme(), LightTheme(look="1.6"), LightTheme(look="poster")),
    LightTheme(style_plain_elements=False),
]
NEEDED: dict[type[BaseElement], type[BaseElement]] = {
    ButtonLink: Button,
    Band: Box,
    Hero: Box,
    ChoiceField: FormField,
    Form: Stack,
}
PRINT = """
import json, sys
from importlib import import_module
from ludic.components import COMPONENT_REGISTRY
from ludic.html import style

import_module(f"ludic.catalog.{sys.argv[1]}")
print(json.dumps({
    cls.__qualname__: style.from_components(cls).to_html()
    for classes in list(COMPONENT_REGISTRY.values())
    for cls in classes
    if cls.__module__ == f"ludic.catalog.{sys.argv[1]}"
}))
"""


def get_catalog() -> list[Any]:
    for name in MODULES:
        import_module(f"ludic.catalog.{name}")
    return [
        cls
        for classes in list(COMPONENT_REGISTRY.values())
        for cls in classes
        if cls.__module__.startswith("ludic.catalog.")
    ]


def has_rule(css: str, name: str) -> bool:
    """Check if there is a rule for the class alone."""
    return bool(re.search(rf"(?m)^\.{re.escape(name)} \{{", css))


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: f"{theme.name}")
def test_every_component_has_the_styles_of_its_classes(theme: Theme) -> None:
    catalog = get_catalog()
    without = style(from_components(theme=theme)).to_html()  # Those of the theme
    alone = {cls: style(from_components(cls, theme=theme)).to_html() for cls in catalog}
    names = {
        name
        for cls in catalog
        for name in cls.classes
        if len(cls.classes) == 1
        and has_rule(alone[cls], name)
        and not has_rule(without, name)
    }
    assert {"stack", "box"} <= names
    for cls in catalog:
        css = style.from_components(cls, theme=theme).to_html()
        for name in cls.classes:
            assert name not in names or has_rule(css, name), (cls, name)
        if cls not in NEEDED:
            expected = style(from_components(cls, theme=theme), type="text/css")
            assert css == expected.to_html(), cls


@pytest.mark.parametrize(("component", "needed"), NEEDED.items())
def test_needed_component_comes_first(component: Any, needed: Any) -> None:
    for theme in THEMES:
        css = style.from_components(component, theme=theme).to_html()
        both = from_components(needed, component, theme=theme)
        assert css == style(both, type="text/css").to_html()
        for given in ((needed, component), (component, needed), (component, component)):
            assert style.from_components(*given, theme=theme).to_html() == css


def test_nothing_depends_on_what_else_is_loaded() -> None:
    """The catalog is loaded here, and only one module of it in the other process."""

    def load(name: str) -> dict[str, str]:
        command = [sys.executable, "-c", PRINT, name]
        root = Path(__file__).parent.parent.parent
        result = subprocess.run(  # noqa: S603
            command, capture_output=True, text=True, check=True, cwd=root
        )
        found: dict[str, str] = json.loads(result.stdout)
        return found

    catalog = get_catalog()
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(MODULES, pool.map(load, MODULES), strict=True))
    for cls in catalog:
        name = cls.__module__.removeprefix("ludic.catalog.")
        html = style.from_components(cls, theme=LightTheme()).to_html()
        assert results[name][cls.__qualname__] == html, cls


def test_components_of_an_application() -> None:
    class Own(Component[AnyChildren, NoAttrs]):
        classes = ["btn"]
        styles = style.use({".own": {"color": "red"}})

        @override
        def render(self) -> div:
            return div(*self.children)

    class OwnLink(ButtonLink):
        classes = ["btn", "own-link"]

    # The class can mean something else there
    assert ".btn" not in style.from_components(Own).to_html()
    assert has_rule(style.from_components(OwnLink).to_html(), "btn")
    # And the catalog never takes the styles of an application
    Own.styles = style.use({".btn": {"color": "red"}})
    assert "color: red" not in style.from_components(ButtonLink).to_html()


def test_component_of_an_application_without_classes() -> None:
    class Nothing(Component[AnyChildren, NoAttrs]):
        classes: ClassVar[Any] = None

        @override
        def render(self) -> div:
            return div(*self.children)

    assert has_rule(style.from_components(ButtonLink).to_html(), "btn")
    assert style.from_components(Nothing).to_html()


def test_large_application_is_not_slower() -> None:
    """Nobody asks its components, whatever is in them."""

    class Meta(type(Component)):  # type: ignore[misc]
        asked = 0

        @property
        def classes(cls) -> list[str]:
            Meta.asked += 1
            return []

    class Large(Component[AnyChildren, NoAttrs], metaclass=Meta):
        @override
        def render(self) -> div:
            return div(*self.children)

    style.from_components(ButtonLink, Form, Table)
    assert Meta.asked == 0


def test_other_ways_stay_as_they_were() -> None:
    for components in ((), (Table,), (Button, ButtonPrimary), (Table, Button)):
        assert style.from_components(*components).to_html() == (
            style(from_components(*components), type="text/css").to_html()
        )
