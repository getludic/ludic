# Themes: colors, fonts, sizes and dark mode

Plain elements in an `HtmlPage` and the components of `ludic.catalog` take their look from a theme. Change the theme instead of writing CSS for them.

## Your own theme

```python
from dataclasses import dataclass, field

from ludic.styles import themes
from ludic.styles.types import Color, ColorRange, Size


@dataclass
class BrandTheme(themes.LightTheme):
    name: str = "brand"
    colors: themes.Colors = field(
        default_factory=lambda: themes.Colors(
            primary=ColorRange(["#1e3a8a", "#1d4ed8", "#dbeafe"]),
        )
    )
    fonts: themes.Fonts = field(
        default_factory=lambda: themes.Fonts(primary="Inter, sans-serif")
    )
    layouts: themes.Layouts = field(
        default_factory=lambda: themes.Layouts(
            sidebar=themes.Sidebar(side_width="18rem"),
            grid=themes.Grid(cell_size=Size(200, "px")),
        )
    )
    code: themes.CodeBlock = field(
        default_factory=lambda: themes.CodeBlock(
            color=Color("#e2e8f0"),
            background_color=Color("#0f172a"),
            style="github-dark",
        )
    )


themes.set_default_theme(BrandTheme())
```

- Call `set_default_theme` when the module of the application is imported. For one page, use `Head(theme=...)` or `theme.use(page)`, and for a part of it `theme.use(part)`, which changes only what components read from `self.theme`.
- `style_plain_elements=False` in a theme or in `Head` turns the look of plain elements off, for a project with its own CSS for them.
- Give every theme its own `name`.
- Write `themes.CodeBlock`, `themes.Sidebar` and so on, because the catalog has components with the same names.
- Create a theme once and not in every request, which is slower.

## What the fields change

| Field | Changes |
|---|---|
| `colors.primary` | links, `code` and `ButtonPrimary` |
| `colors.secondary`, `success`, `info`, `warning`, `danger` | the buttons and messages with these names |
| `colors.white`, `colors.dark` | the background of the page and the text, in a dark theme too |
| `colors.light` | the background of boxes, buttons, `thead`, `blockquote` and `code`, and the borders |
| `fonts` | `primary` for text, `secondary` for headings, `monospace` for code, `size` |
| `headers` | `h1` to `h6`, each `Header(size=..., anchor=...)`. `anchor=True` adds links to the headings `H1` to `H4` |
| `layouts` | `sidebar.side_width`, `switcher.threshold`, `grid.cell_size`, `cover.min_height`, `frame.numerator` and others |
| `code` | colors, line numbers and the Pygments `style` of `CodeBlock`, the colors also of `pre` |
| `buttons` | `color` and `background_color` of `button`, `Button` and `ButtonLink` |
| `measure` | the widest a text gets, 70 characters by default |
| `line_height`, `sizes`, `borders`, `rounding` | spacing, borders and corners everywhere |

A `ColorRange` has the shades of one color from the darkest to the lightest. The color itself is the middle one, and `darken()` and `lighten()` step to the others. If the middle one is hard to read as a link (a contrast below 4.5:1), give links another shade: `ColorRange(["#276662", "#4ecdc4", "#dbf5f3"], text="#237a74")`.

## Dark mode

Give `Head` a second theme. The page follows the setting of the system, and `ColorSchemeToggle` lets the visitor switch it and remembers the choice:

```python
from ludic.catalog.pages import Body, ColorSchemeToggle, Head, HtmlPage
from ludic.html import p
from ludic.styles.themes import DarkTheme, LightTheme

LIGHT, DARK = LightTheme(), DarkTheme()

HtmlPage(
    Head(title="My App", theme=LIGHT, dark_theme=DARK),
    Body(ColorSchemeToggle(), p("Hello!")),
    lang="en",
)
```

Your own dark theme inherits from `DarkTheme`. Colors in `style={...}` or read from `self.theme` in `render()` do not switch, so put them in `styles`.

## Colors in your own components

```python
from typing import override

from ludic import Component, GlobalAttrs
from ludic.html import div, style
from ludic.types import AnyChildren


class Panel(Component[AnyChildren, GlobalAttrs]):
    classes = ["panel"]
    styles = style.use(
        lambda theme: {
            ".panel": {
                "color": theme.colors.dark,
                "background-color": theme.colors.light,
                "border": f"{theme.borders.thin} solid {theme.colors.light.darken(1)}",
                "border-radius": theme.rounding.normal,
                "padding": theme.sizes.m,
                "font-size": theme.fonts.size * 0.9,
            },
            ".panel:hover": {"border-color": theme.colors.primary},
            "@media (max-width: 40rem)": {".panel": {"padding": theme.sizes.xs}},
        }
    )

    @override
    def render(self) -> div:
        return div(*self.children, **self.attrs)
```

- The sizes go from `xxxxs` over `m` to `xxxxl`.

## Links

Links in a text, a list, a table cell or a message are underlined. Links in `nav`, `header` and `footer`, buttons and cards are not, so put a menu made of `ul` and `li` into `nav`. A class with `"text-decoration": "none"` turns the underline off for its links. Do not do that in texts, because the color alone does not tell a link from the text.
