"""Ordinary CSS and themes, which type checkers must accept, see ``valid.py``."""

from dataclasses import dataclass, field, replace
from typing import override

from ludic.attrs import GlobalAttrs
from ludic.catalog.forms import FieldMeta
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.components import Component
from ludic.html import button, div, span, style
from ludic.styles import CSSProperties, GlobalStyles, Theme
from ludic.styles.themes import (
    Colors,
    DarkTheme,
    Fonts,
    Headers,
    LightTheme,
    Look,
    Rounding,
    Sizes,
)
from ludic.styles.types import Color, Size


class Everyday(Component[str, GlobalAttrs]):
    classes = ["everyday"]
    styles = {
        ".a1": {
            "transition-property": "opacity, transform",
            "will-change": "transform",
        },
        ".a2": {"overflow": "clip", "overflow-x": "clip"},
        ".a3": {"overflow": "hidden auto", "float": "inline-start"},
        ".a4": {"display": "flow-root", "contain": "layout"},
        ".a5": {"display": "inherit", "position": "inherit", "cursor": "inherit"},
        ".a6": {"align-items": "start", "align-content": "start", "align-self": "end"},
        ".a7": {"align-items": "safe center", "justify-content": "stretch"},
        ".a8": {
            "background-size": "100% 2px",
            "background-repeat": "no-repeat, repeat",
        },
        ".a9": {"vertical-align": "-0.125em", "background-clip": "text, border-box"},
        ".a10": {"text-align": "inherit", "text-transform": "inherit"},
        ".a11": {"white-space": "break-spaces", "word-break": "break-word"},
        ".a12": {"cursor": "url(hand.svg), pointer", "touch-action": "none"},
        ".a13": {"font-variant-numeric": "lining-nums tabular-nums"},
        ".a14": {"grid-auto-flow": "row dense", "resize": "inline"},
        ".a15": {"list-style-type": "'- '", "text-overflow": "'…'"},
        ".a16": {"animation-fill-mode": "both, none", "visibility": "revert"},
        ".a17": {"font-weight": "inherit", "font-style": "oblique 10deg"},
        ".a18": {"font-weight": "550", "border-collapse": "inherit"},
        ".a19": {"font-weight": "var(--bold)", "font-stretch": "75%"},
        ".a20": {"scroll-snap-type": "x mandatory", "scroll-snap-align": "end start"},
        ".a21": {"text-decoration-line": "underline overline", "user-select": "none"},
        ".a22": {"margin": 0, "line-height": "1.5", "z-index": 10, "flex": 1},
        ".a23": {"pointer-events": "inherit", "object-fit": "cover"},
        # Only the first lines of a text
        ".a24": {
            "display": "-webkit-box",
            "-webkit-box-orient": "vertical",
            "-webkit-line-clamp": 3,
            "overflow": "hidden",
        },
        ".a25": {"-webkit-font-smoothing": "antialiased", "-webkit-appearance": "none"},
    }

    @override
    def render(self) -> div:
        return div(*self.children, **self.attrs)


class AtRules(Component[str, GlobalAttrs]):
    styles = style.use(
        {
            "@media print": {".menu": {"display": "none"}},
            "@page": {"size": "landscape", "margin": "1cm"},
            "@page :first": {"margin": 0, "page-orientation": "upright"},
            "@font-face": {
                "font-family": "Inter",
                "font-weight": "100 900",
                "font-display": "swap",
                "src": "url('/inter.woff2') format('woff2')",
                "unicode-range": "U+0000-00FF",
            },
            "@property --turn": {
                "syntax": "'<angle>'",
                "inherits": "false",
                "initial-value": "0deg",
            },
            "@keyframes spin": {"from": {"rotate": "0deg"}, "to": {"rotate": "1turn"}},
        }
    )

    @override
    def render(self) -> div:
        return div(*self.children)


class Nested(Component[str, GlobalAttrs]):
    styles = {
        ".card": {
            "&": {"color": "black"},
            "&:hover": {"color": "red"},
            "h2, h3": {"margin": "0"},
            "@media (min-width: 40rem)": {"display": "grid", "gap": "1rem"},
        },
        (".x", ".y"): {"color": "red"},
        "@media print": {".card": {"display": "none"}},
    }

    @override
    def render(self) -> div:
        return div(*self.children)


class Themed(Component[str, GlobalAttrs]):
    styles = style.use(
        lambda theme: {
            ".themed": {
                "color": theme.colors.primary,
                "padding": f"{theme.sizes.m} {theme.sizes.l}",
                "border": f"1px solid {theme.colors.line}",
                "margin": theme.sizes.m * 2,
                "font-size": theme.headers.h1.size,
                "font-weight": theme.headers.weight or "bold",
                "border-radius": theme.rounding.normal,
                "line-height": theme.line_height,
                "background": theme.colors.primary.darken(1),
            },
        }
    )

    @override
    def render(self) -> span:
        return span(*self.children, style={"color": self.theme.colors.primary.text})


@dataclass
class Shop(LightTheme):
    name: str = "shop"
    colors: Colors = field(default_factory=lambda: Colors(primary="#8a4516"))
    sizes: Sizes = field(default_factory=lambda: Sizes(m="1rem") * 0.9)
    brand: str = "#fff"


def create_theme(look: Look, color: str | None) -> Theme:
    colors = Colors(primary=color, background=None)
    return LightTheme(look=look, colors=colors, rounding=Rounding() * 0)


theme = LightTheme()
theme.colors.primary = "#123456"
primary: Color = theme.colors.primary
shades = (primary.darken(), DarkTheme().colors.card.lighten(2), primary.text)
themes: list[Theme] = [
    create_theme("label", "#123456"),
    LightTheme(styles={"h1": {"color": "red"}, "th, td": {"border": "none"}}),
    LightTheme(styles=lambda theme: {"h1": {"color": theme.colors.primary}}),
    LightTheme(fonts=Fonts(size="18px"), headers=Headers(h1="3rem", weight=600)),
    LightTheme(page_width="80rem", measure=Size(60, "ch")),
    replace(DarkTheme(), look="poster"),
    replace(LightTheme(), colors=replace(LightTheme().colors, primary="#123456")),
]

box: CSSProperties = {"padding": "1rem", "display": "flex", "z-index": 1}
rules: GlobalStyles = {".a": {"&": {"color": "red"}, "&:hover": {"color": "blue"}}}

SIZES = [{"value": "s", "label": "Small"}, {"value": "m", "label": "Medium"}]
size_field = FieldMeta(kind="select", attrs={"options": SIZES})

page = HtmlPage(
    Head(style(rules), title="x", theme=Shop(), dark_theme=DarkTheme()),
    Body(
        Everyday("a", style=box),
        AtRules("b"),
        Nested("c"),
        Themed("d"),
        button("e", style={"width": "50%", "display": "inline flex"}),
    ),
)
