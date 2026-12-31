"""No rule of the catalog is stronger than one class of an application."""

import re
from collections.abc import Callable, Iterator, Mapping
from typing import Any, get_args

import pytest

from ludic.attrs import NoAttrs
from ludic.base import BaseElement
from ludic.catalog.buttons import Button, ButtonPrimary
from ludic.catalog.layouts import Box
from ludic.components import Component
from ludic.html import style
from ludic.styles import format_styles, from_components
from ludic.styles.collect import get_loaded_components
from ludic.styles.selectors import (
    get_selector_of_class,
    split_selectors,
    weaken_selector,
)
from ludic.styles.themes import DarkTheme, LightTheme, Look, Theme
from ludic.types import AnyChildren

from .cascade import get_specificity

STRONGER: dict[str, str] = {}
"""The rules that need more than one class, with the reason."""


def get_selectors(rules: Mapping[Any, Any]) -> Iterator[str]:
    for key, rule in rules.items():
        for name in key if isinstance(key, tuple) else split_selectors(str(key)):
            if not str(name).startswith("@"):
                yield str(name)
            elif not str(name).startswith(("@keyframes", "@font-face", "@page")):
                yield from get_selectors(rule)


@pytest.mark.parametrize("theme", [LightTheme(), DarkTheme()], ids=lambda x: x.name)
@pytest.mark.parametrize("styled", [True, False])
def test_catalog_is_as_strong_as_one_class(theme: Theme, styled: bool) -> None:
    loaded = [x for x in get_loaded_components() if x.__module__[:6] == "ludic."]
    styles = from_components(*loaded, theme=theme.with_plain_elements(styled))
    selectors = [*get_selectors(styles)]
    assert len(selectors) > 150
    for selector in selectors:
        element = re.sub(r"(::[\w-]+)+$", "", selector) or "*"
        if selector not in STRONGER:
            assert get_specificity(element) <= (0, 1, 0), selector


@pytest.mark.parametrize(
    ("selector", "specificity", "expected"),
    [
        (".btn", (0, 1, 0), ".btn"),
        ("a", (0, 0, 1), "a"),
        (":where(.a .b) > *", (0, 0, 0), ":where(.a .b) > *"),
        (".btn:hover", (0, 2, 0), ".btn:where(:hover)"),
        ("a.btn.primary", (0, 2, 1), ".btn:where(a.primary)"),
        (":not(a).btn", (0, 1, 1), ".btn:where(:not(a))"),
        ("*.a > *", (0, 1, 0), "*.a > *"),
        ("*.a > *.b", (0, 2, 0), ".a > :where(.b)"),
        (".a > b, .c", (0, 1, 1), ".a > :where(b), .c"),
        (".a table tr + td", (0, 1, 3), ".a :where(table) :where(tr) + :where(td)"),
        ("#a.b", (1, 1, 0), ".b:where(#a)"),
        (".a:not(.b.c, d) e", (0, 3, 1), ".a:where(:not(.b.c, d)) :where(e)"),
        (".a:where(.b.c):is(d)", (0, 1, 1), ".a:where(:where(.b.c):is(d))"),
        (".a > :where(b) c", (0, 1, 1), ".a > :where(b) :where(c)"),
        (".a:not([b=')']) > c", (0, 2, 1), ".a:where(:not([b=')'])) > :where(c)"),
        (".a:nth-child(2n + 1)", (0, 2, 0), ".a:where(:nth-child(2n + 1))"),
        (r".md\:a .b", (0, 2, 0), r".md\:a :where(.b)"),
        (r".\31 0 b", (0, 1, 2), r".\31 0 :where(b)"),
        (":is(.a, .b) c", (0, 1, 1), ":is(.a, .b) :where(c)"),
        ("a:is(.b, c)", (0, 1, 1), ":is(.b, c):where(a)"),
        (".a :is(b, c)", (0, 1, 1), ".a :where(b, c)"),
        # Pseudo-elements cannot be in :where
        (".a b::before", (0, 1, 1), ".a :where(b)::before"),
        (".a b:after", (0, 1, 1), ".a :where(b):after"),
        (".a .b ::marker", (0, 2, 0), ".a :where(.b) ::marker"),
        # Without a class
        ("a:hover, .b c", (0, 1, 1), ":where(a:hover):not(._), .b :where(c)"),
        ("#a[b='.c, d']", (1, 1, 0), ":where(#a[b='.c, d']):not(._)"),
        (".a /* > */ b", (0, 1, 1), ":where(.a /* > */ b):not(._)"),
        (
            "dl:not(.a) > dd ~ *",
            (0, 1, 2),
            ":where(dl:not(.a)) > :where(dd) ~ *:not(._)",
        ),
    ],
)
def test_selectors(selector: str, specificity: Any, expected: str) -> None:
    assert weaken_selector(selector) == (specificity, expected)


def test_selectors_of_elements() -> None:
    assert get_selector_of_class("th, .td") == ":where(th):not(._), .td"
    assert get_selector_of_class("::selection") == ":not(._)::selection"


def test_order_of_the_rules() -> None:
    """The rule that was stronger is later, and an application comes after all."""

    class Own(Component[AnyChildren, NoAttrs]):
        classes = ["own"]
        styles = style.use(
            {
                ".own": {"color": "red"},
                "@media print": {".own": {"color": "blue"}},
                ".own .btn": {"color": "green"},
                ".btn": {"top": "0"},
            }
        )

    css = format_styles(from_components(Own, ButtonPrimary, Button, Box))
    order = [
        css.index(x)
        for x in (
            ".btn {",
            ".btn:where(:hover)",
            ".btn:where(.primary)",
            ".own {",
            "@media print { .own {",
            "\n.own .btn {",
        )
    ]
    assert order == sorted(order)
    # The declarations of the same selector are together, as before
    [button] = re.findall(r"^\.btn \{.*", css, re.MULTILINE)
    assert "top: 0;" in button and "display: inline-block;" in button


@pytest.fixture
def create_own() -> Callable[[Any], type[BaseElement]]:
    def create(rules: Any) -> type[BaseElement]:
        class Own(Component[AnyChildren, NoAttrs]):
            styles = rules

        return Own

    return create


type CreateOwn = Callable[[Any], type[BaseElement]]


def get_last(css: str, selector: str, name: str) -> str:
    """Get the value from the last rule with this selector, also inside of at-rules."""
    pattern = rf"(?:^|[{{}}] ?){re.escape(selector)} {{([^}}]*)}}"
    values = [
        match[1]
        for rule in re.findall(pattern, css, re.MULTILINE)
        for match in re.finditer(rf"(?:^|[; ]){re.escape(name)}: ([^;]+);", rule)
    ]
    return values[-1] if values else ""


@pytest.mark.parametrize("look", [None, *get_args(Look.__value__)])
def test_a_class_of_the_application_wins_over_a_look(
    look: Any, create_own: CreateOwn
) -> None:
    loaded = [x for x in get_loaded_components() if x.__module__[:6] == "ludic."]
    styles: Any = {".btn": {"rotate": "1deg"}, ".own": {"rotate": "1deg"}}
    theme = LightTheme(look=look, styles=styles)
    singles: dict[str, dict[str, str]] = {}
    for key, rule in from_components(*loaded, theme=theme).items():
        if re.fullmatch(r"\.[\w-]+", selector := str(key)):
            names = {str(name): "mine" for name in rule}
            singles.setdefault(selector, {}).update(names)
    assert sum(map(len, singles.values())) > 100

    own = create_own(singles)
    for components in ([*loaded, own], [own, *loaded]):
        css = format_styles(from_components(*components, theme=theme))
        for selector, names in singles.items():
            for name in names:
                assert get_last(css, selector, name) == "mine", (selector, name)


def test_other_rules_of_the_catalog_stay_stronger(create_own: CreateOwn) -> None:
    """``.btn`` of an application is for a plain button, as in 1.6."""
    own = create_own({".btn": {"background-color": "red", "filter": "none"}})
    theme = LightTheme(styles={".btn": {"border-radius": "0"}})
    for components in ((ButtonPrimary, own), (own, ButtonPrimary)):
        css = format_styles(from_components(*components, theme=theme))
        last = css.rindex("background-color: red;")
        assert css.count("background-color: red;") == 1
        assert (
            last < css.index(".btn:where(:hover)") < css.index(".btn:where(.primary)")
        )


@pytest.mark.parametrize(
    ("own", "other", "is_repeated"),
    [
        ("border", "border-color", True),
        ("border-color", "border", True),
        ("border-left", "border-inline-start", True),
        ("border-color", "border-radius", False),
        ("border-top-left-radius", "border-radius", True),
        ("border-spacing", "border-width", False),
        ("margin", "margin-block-start", True),
        ("margin-left", "margin-inline", True),
        ("margin", "padding", False),
        ("width", "inline-size", True),
        ("max_width", "max-inline-size", True),
        ("width", "max-inline-size", False),
        ("height", "block-size", True),
        ("line-height", "font", True),
        ("line-height", "font-size", False),
        ("font-weight", "font-size", False),
        ("top", "inset-block", True),
        ("text-align", "text-align-last", True),
        ("column-gap", "gap", True),
        ("background", "background-color", True),
        ("color", "background-color", False),
        ("--own", "--own-color", True),
    ],
)
def test_only_what_a_theme_changes_too_is_repeated(
    own: str, other: str, is_repeated: bool, create_own: CreateOwn
) -> None:
    """A theme has its own rule for the class, which is after the one of the catalog."""
    styles: Any = {".btn": {other: "inherit"}}
    theme = LightTheme(styles=styles)
    mine = create_own({".btn": {own: "unset"}})
    css = format_styles(from_components(ButtonPrimary, mine, theme=theme))
    [*_, rule] = re.findall(r"^\.btn \{ (.*) \}", css, re.MULTILINE)
    name = own.replace("_", "-")
    assert rule == f"{other}: inherit;" + f" {name}: unset;" * is_repeated


def test_what_is_not_a_rule_for_elements_stays(create_own: CreateOwn) -> None:
    styles: Any = {
        "@keyframes x": {"from": {"top": "0"}},
        "@media print": {".btn": {"top": "0"}, "p": {"top": "0"}},
    }
    mine = create_own({"from": {"top": "1px"}, ".btn": {"top": "1px"}})
    theme = LightTheme(styles=styles)
    css = format_styles(from_components(ButtonPrimary, mine, theme=theme))
    assert "@keyframes x { from { top: 0; } }" in css
    assert "@media print { .btn { top: 1px; } }" in css
    assert "@media print { :where(p):not(._) { top: 0; } }" in css
