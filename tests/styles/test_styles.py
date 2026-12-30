import copy
import json
from dataclasses import dataclass, replace
from functools import cached_property
from typing import Any

import pytest

from ludic import html, svg
from ludic.attrs import Attrs
from ludic.components import Component
from ludic.html import style
from ludic.styles import format_styles, from_components, from_loaded
from ludic.styles.collect import collect_styles
from ludic.styles.linked import StartupStyles
from ludic.styles.selectors import _weaken, weaken_selector
from ludic.styles.themes import Colors, DarkTheme, LightTheme, Theme
from ludic.styles.types import Color, ColorRange, Size
from ludic.types import AnyChildren, Safe

from . import FooTheme


class A(Component[AnyChildren, Attrs]):
    styles = {
        "a": {
            "color": "red",
        },
        ".content": {
            "background": "#ffe",
            "padding": "10px",
        },
        ".content > p": {
            "color": "blue",
            "font-size": "20px",
        },
    }


class B(Component[AnyChildren, Attrs]):
    styles = {
        "a.test": {
            "color": "blue",
        },
    }


def test_styles_formatting() -> None:
    assert style(
        {
            "a": {
                "text-decoration": "none",
                "color": "red",
            },
            "a:hover": {
                "color": "blue",
                "text-decoration": "underline",
            },
        }
    ).to_html() == (
        "<style>\n"
        "a { text-decoration: none; color: red; }\n"
        "a:hover { color: blue; text-decoration: underline; }\n"
        "</style>"
    )


def test_styles_nested_formatting() -> None:
    assert style(
        # The types do not allow mixing properties and nested selectors.
        {  # ty: ignore[invalid-argument-type]
            "p.message": {
                "color": "black",  # type: ignore[dict-item]
                "background": "yellow",  # type: ignore[dict-item]
                "padding": "10px",  # type: ignore[dict-item]
                "a": {
                    "color": "red",
                    "text-decoration": "none",
                },
                "a:hover": {
                    "text-decoration": "underline",
                },
            },
        }
    ).to_html() == (
        "<style>\n"
        "p.message { color: black; background: yellow; padding: 10px; }\n"
        "p.message a { color: red; text-decoration: none; }\n"
        "p.message a:hover { text-decoration: underline; }\n"
        "</style>"
    )


def test_nested_styles_stay_before_the_next_rule() -> None:
    styles: Any = {
        ".card": {
            "padding": "2rem",
            "h2": {"font-size": "3rem"},
            "p": {"padding": "2rem"},
        },
        "@media (max-width: 48em)": {
            ".card": {
                "padding": "1rem",
                "h2": {"font-size": "1rem"},
                "p": {"padding": "1rem"},
            },
            ".last": {"top": 0},
        },
    }
    assert format_styles(styles) == (
        ".card { padding: 2rem; }\n"
        ".card h2 { font-size: 3rem; }\n"
        ".card p { padding: 2rem; }\n"
        "@media (max-width: 48em) { "
        ".card { padding: 1rem; } "
        ".card h2 { font-size: 1rem; } "
        ".card p { padding: 1rem; } "
        ".last { top: 0; } "
        "}"
    )


def test_deeply_nested_styles() -> None:
    styles: Any = {
        "a": {"b": {"c": {"top": 1}, "top": 2}, "top": 3, "u": {"top": 4}},
        "e": {"top": 5},
    }
    assert format_styles(styles) == (
        "a { top: 3; }\n"
        "a b { top: 2; }\n"
        "a b c { top: 1; }\n"
        "a u { top: 4; }\n"
        "e { top: 5; }"
    )


def test_nested_styles_of_several_selectors() -> None:
    styles: Any = {
        ("a", "b"): {"top": 1, ("c", "d"): {"top": 2}, "e": {"top": 3}},
        "f": {"top": 4},
    }
    assert format_styles(styles) == (
        "a { top: 1; }\n"
        "b { top: 1; }\n"
        "a c { top: 2; }\n"
        "b c { top: 2; }\n"
        "a d { top: 2; }\n"
        "b d { top: 2; }\n"
        "a e { top: 3; }\n"
        "b e { top: 3; }\n"
        "f { top: 4; }"
    )


@pytest.mark.parametrize(
    ("parent", "selector", "expected"),
    [
        (".a", "p", ".a p"),
        (".a", "> p", ".a > p"),
        (".a", ":hover", ".a :hover"),
        (".a", "&:hover", ".a:hover"),
        (".a", "&.b", ".a.b"),
        (".a", "& > p", ".a > p"),
        (".a", ".dark &", ".dark .a"),
        (".a", "& + &", ".a + .a"),
        (".a", "&, p", ".a, .a p"),
        (".a", ":not(&)", ":not(.a)"),
        (".a", "p:not(& > p, b)", "p:not(.a > p, b)"),
        (".a", "h2, h3", ".a h2, .a h3"),
        (".a", "h2,\n  h3,", ".a h2, .a h3"),
        (".a, .b", "p", ".a p, .b p"),
        (".a, .b", "h2, h3", ".a h2, .b h2, .a h3, .b h3"),
        (".a, .b", "&:hover", ".a:hover, .b:hover"),
        (".a, .b", "& + &", ".a + .a, .a + .b, .b + .a, .b + .b"),
        (".a, .b", ":not(&) p", ":not(:is(.a, .b)) p"),
        # These are not a list and not the parent
        (".a", ":is(h2, h3)", ".a :is(h2, h3)"),
        (":is(.a, .b)", "p, b", ":is(.a, .b) p, :is(.a, .b) b"),
        (".a", '[title="a, b"]', '.a [title="a, b"]'),
        (".a", 'a[href*="x&y"]', '.a a[href*="x&y"]'),
        (".a", "&[href='x&(,']", ".a[href='x&(,']"),
        (".a", "[title='\\'&,']", ".a [title='\\'&,']"),
        (".a", "[data-x=a&b]", ".a [data-x=a&b]"),
        (".a", r".sm\,x, .\&y", r".a .sm\,x, .a .\&y"),
        (".a", "p /* &, */, b", ".a p /* &, */, .a b"),
        # The space is the end of an escape, without it ``b`` would be a part of it
        (r".a\2c , .b", "&b", r".a\2c b, .bb"),
        (r".a\\2c , .b", "&-b", r".a\\2c-b, .b-b"),
        ("x,a\\ ", "&b", "xb, a\\ b"),
        (".a\xa0, .b", "&b", ".a\xa0b, .bb"),
        # There would be 2 ** 7 combinations
        (".a, .b", "&" * 7, ":is(.a, .b)" * 7),
        (
            ".a, .b",
            f"{'&' * 7} :not(&), &",
            f"{':is(.a, .b)' * 7} :not(:is(.a, .b)), .a, .b",
        ),
    ],
)
def test_nested_selectors(parent: str, selector: str, expected: str) -> None:
    styles: Any = {parent: {selector: {"top": 0}}}
    assert format_styles(styles) == f"{expected} {{ top: 0; }}"
    printed: Any = {"@media print": styles}
    assert format_styles(printed) == (f"@media print {{ {expected} {{ top: 0; }} }}")
    inside: Any = {parent: {"@media print": {selector: {"top": 0}}}}
    assert format_styles(inside) == format_styles(printed)
    # Every item of a tuple is a rule of its own
    several: Any = {(parent, "i"): {selector: {"top": 0}}}
    assert format_styles(several).startswith(f"{expected} {{ top: 0; }}\n")


@pytest.mark.parametrize(
    ("key", "name"),
    [
        *(("margin", "margin"), ("--size", "--size"), ("-webkit-mask", "-webkit-mask")),
        *(("font_size", "font-size"), ("COLOR", "color"), (" top ", "top")),
        *((Safe("width"), "width"), (t"margin-{'left'}", "margin-left")),
    ],
)
@pytest.mark.parametrize("value", [{}, {"&:hover": {"top": 0}}, {"a": 1}])
def test_dictionary_is_not_the_value_of_a_property(
    key: Any, name: str, value: Any
) -> None:
    rule = {"top": 0, key: value}
    message = f"^'{name}' is a property of CSS, .* write '& {name}'"
    several: tuple[Any, ...] = (
        {".a": rule},
        {(".a", ".b"): rule},
        {".a": {"&:hover": rule}},
        {".a": {"@media print": rule}},
        {"@media print": {".a": rule}},
        {"@keyframes x": {"from": rule}},
    )
    for styles in several:
        with pytest.raises(TypeError, match=message):
            format_styles(styles)
        with pytest.raises(TypeError, match=message):
            style(styles).to_html()
        with pytest.raises(TypeError, match=message):
            collect_styles([], LightTheme(styles=styles)).css  # noqa: B018


def test_selector_of_a_theme_in_a_tstring() -> None:
    name = "x, body"
    styles: Any = {t".a-{'b'}": {t"&.{'c'}": {"top": 0}}, t".a-{name}": {"top": 1}}
    css = collect_styles([], LightTheme(styles=styles)).rules.css
    assert css == (".a-x\\2c \\20 body { top: 1; }\n.a-b:where(.c) { top: 0; }")


def test_long_selectors_are_not_kept_in_memory() -> None:
    for length, kept in ((1999, 1), (2000, 0), (50_000, 0)):
        _weaken.cache_clear()
        selector = ".a.".ljust(length, "b")
        assert weaken_selector(selector) == ((0, 2, 0), f".a:where({selector[2:]})")
        assert _weaken.cache_info().currsize == kept


# Chrome knows them, but they are not in the types
OTHER_PROPERTIES = """
app-region buffered-rendering color-adjust color-rendering column-rule-break
column-rule-inset column-rule-inset-cap column-rule-inset-cap-end
column-rule-inset-cap-start column-rule-inset-end column-rule-inset-junction
column-rule-inset-junction-end column-rule-inset-junction-start column-rule-inset-start
column-rule-visibility-items flow-tolerance glyph-orientation-horizontal
glyph-orientation-vertical page-margin-safety page-orientation perspective-origin-x
perspective-origin-y row-rule row-rule-break row-rule-color row-rule-inset
row-rule-inset-cap row-rule-inset-cap-end row-rule-inset-cap-start row-rule-inset-end
row-rule-inset-junction row-rule-inset-junction-end row-rule-inset-junction-start
row-rule-inset-start row-rule-style row-rule-visibility-items row-rule-width rule
rule-break rule-color rule-inset rule-inset-cap rule-inset-end rule-inset-junction
rule-inset-start rule-overlap rule-style rule-visibility-items rule-width
scroll-snap-margin scroll-snap-margin-bottom scroll-snap-margin-left
scroll-snap-margin-right scroll-snap-margin-top size speak supported-color-schemes
text-decoration-skip transform-origin-x transform-origin-y transform-origin-z
""".split()


@pytest.mark.parametrize("name", OTHER_PROPERTIES)
def test_other_names_of_properties(name: str) -> None:
    for key in (name, name.replace("-", "_"), f" {name.upper()} "):
        styles: Any = {".a": {key: {"b": {"top": 0}}}}
        with pytest.raises(TypeError, match=f"^'{name}' is a property of CSS"):
            format_styles(styles)
    plain: Any = {".a": {name: "x"}}
    assert format_styles(plain) == f".a {{ {name}: x; }}"


def test_names_of_elements_are_not_properties() -> None:
    modules = [vars(module).values() for module in (html, svg)]
    names = {getattr(item, "html_name", None) for items in modules for item in items}
    # Those of HTML and SVG that Ludic does not have, and custom elements
    names |= set(
        "acronym applet basefont bgsound big blink center dir font frame frameset "
        "marquee menuitem nobr noembed noframes param plaintext rb rtc spacer strike "
        "tt xmp animate animateMotion animateTransform clipPath cursor defs desc "
        "ellipse feBlend feFlood feImage feOffset feTile filter font-face "
        "foreignObject g glyph hkern image linearGradient marker mask metadata "
        "missing-glyph mpath pattern polygon radialGradient rect script set stop style "
        "switch symbol text textPath title tref tspan use view vkern "
        "rule-editor row-rules app-region-map size-chart page-header".split()
    )
    assert {"div", "table", "path"} < names
    for name in names - {None}:
        styles: Any = {".a": {name: {"top": 0}}}
        assert format_styles(styles) == f".a {name} {{ top: 0; }}"


def test_size_of_a_page() -> None:
    page: Any = {"size": "A4", "margin": 0, "@top-left": {"content": "'x'"}}
    expected = "@page { size: A4; margin: 0; @top-left { content: 'x'; } }"
    assert format_styles({"@page": page}) == expected
    assert format_styles({".a": {"@page": page}}) == expected


def test_dictionaries_that_are_rules() -> None:
    rule: Any = {"top": 0}
    names = ("cursor", "filter", "font", "marker", "mask", "h2", "& text-box", "my-a")
    for name in names:
        expected = f".a {name.removeprefix('& ')} {{ top: 0; }}"
        assert format_styles({".a": {name: rule}}) == expected
    # On the first level, there are only selectors
    assert format_styles({"margin": rule}) == "margin { top: 0; }"
    styles: Any = {"@media print": {"margin": rule}}
    assert format_styles(styles) == "@media print { margin { top: 0; } }"


@pytest.mark.parametrize("value", ["[]", '["a", "b"]', '[{",b": {"top": 1}}]', "null"])
def test_values_from_json_that_are_left_out(value: str) -> None:
    for name in ("margin", "--size", "font"):
        styles: Any = {".a": {"top": 0, name: json.loads(value)}}
        assert format_styles(styles) == ".a { top: 0; }"


def test_values_from_json() -> None:
    for value, text in (("true", "True"), ("-1.5", "-1.5"), ("NaN", "nan")):
        styles: Any = {".a": {"margin": json.loads(value)}}
        assert format_styles(styles) == f".a {{ margin: {text}; }}"


def test_selectors_without_a_parent_stay_as_they_are() -> None:
    styles: Any = {
        "th,td": {"top": 0},
        "&:hover ,b": {"top": 0},
        "@keyframes x": {"from, to": {"top": 0}},
    }
    assert format_styles(styles) == (
        "th,td { top: 0; }\n"
        "&:hover ,b { top: 0; }\n"
        "@keyframes x { from, to { top: 0; } }"
    )


def test_deeply_nested_lists_of_selectors() -> None:
    styles: Any = {".a": {"b, i": {"top": 1, "&:hover, u": {"top": 2}}}}
    assert format_styles(styles) == (
        ".a b, .a i { top: 1; }\n.a b:hover, .a i:hover, .a b u, .a i u { top: 2; }"
    )


def test_at_rules_that_do_not_depend_on_the_selector_around() -> None:
    styles: Any = {
        ".a": {
            "@keyframes x": {"from, to": {"top": 0}},
            "@font-face": {"font-family": "x"},
        }
    }
    assert format_styles(styles) == (
        "@keyframes x { from, to { top: 0; } }\n@font-face { font-family: x; }"
    )


def test_at_rule_inside_of_a_selector() -> None:
    styles: Any = {
        ("a", "b"): {
            "top": 1,
            "@media print": {
                "top": 2,
                "c": {"top": 3},
                "@supports (top: 0)": {"top": 4},
            },
            "u": {"top": 5},
        },
        "e": {"top": 6},
    }
    assert format_styles(styles) == (
        "a { top: 1; }\n"
        "b { top: 1; }\n"
        "@media print { "
        "a { top: 2; } b { top: 2; } "
        "a c { top: 3; } b c { top: 3; } "
        "@supports (top: 0) { a { top: 4; } b { top: 4; } } "
        "}\n"
        "a u { top: 5; }\n"
        "b u { top: 5; }\n"
        "e { top: 6; }"
    )


def test_styles_with_at_rule() -> None:
    assert (
        style(
            {
                ".htmx-settling": {
                    "opacity": "100",
                },
                "@keyframes lds-ellipsis1": {
                    "0%": {
                        "transform": "scale(0)",
                        "color": "red",
                    }
                },
                "@layer state": {
                    ".alert": {
                        "background-color": "brown",
                    },
                    "p": {
                        "padding": "10px",
                    },
                },
            }
        ).to_html()
    ) == (
        "<style>\n"
        ".htmx-settling { opacity: 100; }\n"
        "@keyframes lds-ellipsis1 { 0% { transform: scale(0); color: red; } }\n"
        "@layer state { .alert { background-color: brown; } p { padding: 10px; } }\n"
        "</style>"
    )


def test_styles_with_several_at_rules_in_one_key() -> None:
    assert format_styles(
        {("@media print", "@media screen"): {".a": {"color": "red"}}}
    ) == ("@media print { .a { color: red; } }\n@media screen { .a { color: red; } }")


def test_styles_collection() -> None:
    assert style.from_components(A, B, theme=FooTheme()).to_html() == (
        '<style type="text/css">\n'
        "a { color: red; }\n"
        ".content { background: #ffe; padding: 10px; }\n"
        ".content > p { color: blue; font-size: 20px; }\n"
        "a.test { color: blue; }\n"
        "</style>"
    )


def test_styles_collection_with_attributes() -> None:
    dark = style.from_components(
        B, theme=FooTheme(), media="(prefers-color-scheme: dark)", id="dark"
    )
    assert dark.to_html() == (
        '<style media="(prefers-color-scheme: dark)" id="dark" type="text/css">\n'
        "a.test { color: blue; }\n"
        "</style>"
    )


def test_styles_load_with_attributes() -> None:
    loaded = style.load(theme=FooTheme(), media="print")
    assert loaded.attrs == {"media": "print", "type": "text/css"}


class C(Component[AnyChildren, Attrs]):
    styles = {
        "a.test": {
            "text-decoration": "none",
        },
        "@media (max-width: 40rem)": {
            ".content": {"padding": "0"},
        },
    }


class D(Component[AnyChildren, Attrs]):
    styles = {
        "a.test": {
            "color": "green",
        },
        "@media (max-width: 40rem)": {
            ".content": {"margin": "0"},
            ".sidebar": {"display": "none"},
        },
    }


def test_styles_collection_merges_the_same_selectors() -> None:
    assert style.from_components(B, C, D, theme=FooTheme()).to_html() == (
        '<style type="text/css">\n'
        "a.test { color: green; text-decoration: none; }\n"
        "@media (max-width: 40rem) { .content { padding: 0; } }\n"
        "@media (max-width: 40rem) { "
        ".content { margin: 0; } "
        ".sidebar { display: none; } "
        "}\n"
        "</style>"
    )


PHONE = "@media (max-width: 48em)"


def create_card(name: str, **attrs: Any) -> Any:
    """Create a component with other styles for phones."""
    styles = {
        f".{name}": {"padding": "2rem"},
        PHONE: {f".{name}": {"padding": "1rem"}},
    }
    return type(name, (Component,), {"styles": styles, **attrs})


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch, empty_cache: list[Any]) -> Any:
    """Let the test create components that are gone after it."""
    registry: dict[str, Any] = {}
    monkeypatch.setattr("ludic.components.COMPONENT_REGISTRY", registry)
    return registry


@pytest.mark.usefixtures("registry")
def test_at_rules_stay_after_the_styles_of_their_component() -> None:
    cards = [create_card(name) for name in ("a", "b", "c")]
    expected = (
        ".a { padding: 2rem; }\n"
        "@media (max-width: 48em) { .a { padding: 1rem; } }\n"
        ".b { padding: 2rem; }\n"
        "@media (max-width: 48em) { .b { padding: 1rem; } }\n"
        ".c { padding: 2rem; }\n"
        "@media (max-width: 48em) { .c { padding: 1rem; } }"
    )
    styles = from_components(*cards)
    assert format_styles(styles) == expected
    assert styles[PHONE] == {".a": {"padding": "1rem"}}
    assert styles == from_components(*cards) != from_components(*cards[:2])
    assert format_styles(copy.deepcopy(styles)) == expected
    assert style(styles).to_html() == f"<style>\n{expected}\n</style>"

    values, _, rules = format_styles(from_loaded()).partition("\n")
    assert values.startswith(":root { --ludic-measure: 70ch; ")
    assert rules == expected
    assert from_loaded(cache=True).css == f"{values}\n{expected}"
    assert from_loaded(cache=True) == from_loaded()
    assert from_loaded() == from_loaded(cache=True)
    assert [*StartupStyles().get("light").values()][0].css == f"{values}\n{expected}"


@pytest.mark.usefixtures("registry")
def test_inherited_at_rules_are_not_repeated() -> None:
    parent = create_card("a")
    child = type("Child", (parent,), {})
    assert format_styles(from_components(parent, create_card("b"), child)) == (
        ".a { padding: 2rem; }\n"
        "@media (max-width: 48em) { .a { padding: 1rem; } }\n"
        ".b { padding: 2rem; }\n"
        "@media (max-width: 48em) { .b { padding: 1rem; } }"
    )
    assert from_components(child) == from_components(parent)


@pytest.mark.usefixtures("registry")
def test_at_rules_of_collected_styles() -> None:
    cards = [create_card(name) for name in ("a", "b")]
    styles = from_components(*cards)
    collected = create_card("all", styles=styles)
    assert from_components(collected) == styles
    css = format_styles(from_components(cards[0], collected))
    assert css.count(PHONE) == 3


@pytest.mark.usefixtures("registry")
def test_keys_of_repeated_at_rules() -> None:
    styles = from_components(create_card("a"), create_card("b"))
    first, second = (key for key in styles if str(key).startswith("@"))
    assert str(first) == str(second) == PHONE
    assert first == PHONE != second
    assert second != first


@pytest.mark.usefixtures("registry")
def test_declaration_without_a_selector_is_skipped() -> None:
    card = create_card("a", styles={"color": "red", ".a": {"top": 0}})
    assert from_components(card) == {".a": {"top": 0}}


@pytest.mark.usefixtures("registry")
def test_fonts_of_two_components() -> None:
    fonts = [
        create_card(name, styles={"@font-face": {"font-family": name, "src": "x"}})
        for name in ("One", "Two")
    ]
    assert format_styles(from_components(*fonts)) == (
        "@font-face { font-family: One; src: x; }\n"
        "@font-face { font-family: Two; src: x; }"
    )


@pytest.mark.usefixtures("registry")
def test_at_rules_in_one_key_of_two_components() -> None:
    cards = [
        create_card(name, styles={("p", "@media print", PHONE): {name: {"top": 0}}})
        for name in ("a", "b")
    ]
    assert format_styles(from_components(*cards)) == (
        "p a { top: 0; }\n"
        "p b { top: 0; }\n"
        "@media print { a { top: 0; } }\n"
        "@media (max-width: 48em) { a { top: 0; } }\n"
        "@media print { b { top: 0; } }\n"
        "@media (max-width: 48em) { b { top: 0; } }"
    )


def test_collecting_skips_styles_that_are_not_a_mapping() -> None:
    invalid: Any = type("Invalid", (A,), {"styles": "a { color: red; }"})
    assert from_components(invalid, B) == {"a.test": {"color": "blue"}}


@pytest.mark.parametrize("theme", [LightTheme(), DarkTheme()])
def test_cached_styles_are_the_same(theme: Theme) -> None:
    expected = style.load(theme=theme).to_html()

    assert style.load(theme=theme, cache=True).to_html() == expected
    assert style.load(theme=theme, cache=True).to_html() == expected
    assert from_loaded(theme=theme, cache=True) == from_loaded(theme=theme)


@pytest.fixture
def empty_cache(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    cache: list[Any] = []
    monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", cache)
    return cache


@pytest.fixture
def themed_component() -> None:
    class Themed(Component[AnyChildren, Attrs]):
        styles = style.use(
            lambda theme: {
                ".themed": {
                    "color": theme.colors.primary.darken(1),
                    "margin": theme.measure * 100,
                    "padding": str(getattr(theme, "extra", "")),
                }
            }
        )


@dataclass
class ExtraTheme(LightTheme):
    extra: Any = None


@dataclass(slots=True)
class SlotsTheme(LightTheme):
    extra: Any = None


class PlainTheme(LightTheme):
    def __init__(self, extra: str) -> None:
        super().__init__()
        self.extra = extra


class PropertyTheme(LightTheme):
    extra = "property"


class CachedPropertyTheme(LightTheme):
    @cached_property
    def extra(self) -> str:
        return "cached"


def _changed_in_a_shallow_copy() -> tuple[Theme, Theme]:
    theme = LightTheme()
    from_loaded(cache=True, theme=theme)
    changed = copy.copy(theme)
    changed.colors.primary = Color("#123456")
    return LightTheme(), changed


def _with_another_attribute() -> tuple[Theme, Theme]:
    theme: Any = LightTheme()
    theme.extra = "a"
    return LightTheme(), theme


@pytest.mark.parametrize(
    "create",
    [
        lambda: (LightTheme(), LightTheme(colors=Colors(primary=Color("#123456")))),
        lambda: (LightTheme(), replace(LightTheme(), measure=Size(5, "ch"))),
        _changed_in_a_shallow_copy,
        _with_another_attribute,
        # Equal as texts, but not the same
        lambda: (
            LightTheme(colors=Colors(primary=ColorRange(["#111", "#222", "#333"]))),
            LightTheme(colors=Colors(primary=ColorRange(["#000", "#222", "#333"]))),
        ),
        lambda: (LightTheme(measure=Size(1.001)), LightTheme(measure=Size(1.004))),
        lambda: (LightTheme(), PropertyTheme()),
        lambda: (PlainTheme("a"), PlainTheme("b")),
        lambda: (SlotsTheme(extra="a"), SlotsTheme(extra="b")),
        lambda: (ExtraTheme(extra=["a", {"b": 1}]), ExtraTheme(extra=["a", {"b": 2}])),
        lambda: (ExtraTheme(extra={1}), ExtraTheme(extra={2})),
    ],
)
def test_cached_styles_of_themes_with_the_same_name(
    create: Any, empty_cache: list[Any], themed_component: None
) -> None:
    themes = create()
    assert themes[0].name == themes[1].name
    expected = [format_styles(from_loaded(theme=theme)) for theme in themes]
    assert expected[0] != expected[1]

    for _ in range(2):
        cached = [from_loaded(cache=True, theme=theme) for theme in themes]
        assert [styles.css for styles in cached] == expected
    assert cached[0].version != cached[1].version


@pytest.mark.parametrize(
    "create",
    [
        LightTheme,
        DarkTheme,
        CachedPropertyTheme,
        lambda: SlotsTheme(extra="a"),
        lambda: ExtraTheme(extra=["a", ("b", {"c": Size(1)})]),
    ],
)
def test_themes_with_the_same_values_share_cached_styles(
    create: Any, empty_cache: list[Any], themed_component: None
) -> None:
    styles = from_loaded(cache=True, theme=create())
    assert from_loaded(cache=True, theme=create()) is styles
    assert from_loaded(cache=True, theme=copy.copy(create())) is styles


def test_rules_are_compared_only_with_the_last_ones(
    empty_cache: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """With one rule for each of 100 customers, every page needed 60 ms for it."""
    compared: list[Any] = []

    def is_same(old: Any, new: Any) -> bool:
        compared.append(old)
        return bool(old == new)

    monkeypatch.setattr("ludic.styles.collect._is_same", is_same)
    for index in range(20):
        rules: Any = {".customer": {"width": f"{index}px"}}
        from_loaded(cache=True, theme=LightTheme(name=f"a{index}", styles=rules))
        assert len(compared) <= 2 * index
    # The same rules are still shared, although another theme was in between
    first, _, last = (
        from_loaded(cache=True, theme=theme)
        for theme in (LightTheme(), LightTheme(styles=rules), DarkTheme())
    )
    assert first.rules is last.rules


def test_cache_does_not_grow_with_themes_created_in_requests(
    empty_cache: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ludic.styles.collect._MAX_THEMES", 3)
    for width in range(10):
        name = f"customer-{width // 2}"
        theme = LightTheme(name=name, line_height=width)
        styles = from_loaded(cache=True, theme=theme)
        assert from_loaded(cache=True, theme=theme) is styles
        assert styles.css == format_styles(from_loaded(theme=theme))
    assert len(empty_cache) == 3
    # The large part is there only once
    assert len({id(entry.styles.rules) for entry in empty_cache}) == 1
