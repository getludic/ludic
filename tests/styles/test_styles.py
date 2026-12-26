from typing import Any

import pytest

from ludic.attrs import Attrs
from ludic.components import COMPONENT_REGISTRY, Component
from ludic.html import style
from ludic.styles import format_styles, from_components, from_loaded
from ludic.styles.themes import DarkTheme, LightTheme, Theme
from ludic.types import AnyChildren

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
        "@media (max-width: 40rem) { "
        ".content { padding: 0; margin: 0; } "
        ".sidebar { display: none; } "
        "}\n"
        "</style>"
    )


def test_collecting_skips_styles_that_are_not_a_mapping() -> None:
    invalid: Any = type("Invalid", (A,), {"styles": "a { color: red; }"})
    try:
        assert from_components(invalid, B) == {"a.test": {"color": "blue"}}
    finally:
        del COMPONENT_REGISTRY["Invalid"]


@pytest.mark.parametrize("theme", [LightTheme(), DarkTheme()])
def test_cached_styles_are_the_same(
    theme: Theme, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", {})
    expected = style.load(theme=theme).to_html()

    assert style.load(theme=theme, cache=True).to_html() == expected
    assert style.load(theme=theme, cache=True).to_html() == expected
    assert from_loaded(theme=theme, cache=True) == from_loaded(theme=theme)
