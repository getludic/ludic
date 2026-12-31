# Themes: colors, fonts, sizes and dark mode

The components of `ludic.catalog` and plain elements in an `HtmlPage` take their look from a theme. A theme is a short list of values, written as in CSS.

## A finished look

```python
from ludic.styles.themes import Colors, LightTheme, set_default_theme

SHOP = LightTheme(
    look="label",
    colors=Colors(primary="#8a4516"),
    page_width="60rem",
    styles={".card": {"padding": "2rem"}},
)
set_default_theme(SHOP)
```

- For whom each `look` is, is in the table in `SKILL.md`. There is no command and no function that lists them, because a type checker shows the names, and so does the error for a wrong one.
- A look changes the values of the theme, such as the letters, headings, lines, corners and most colors, which it makes from `primary`. It also has rules for the components and for plain elements. The HTML stays the same, so you can change the look at any time. On a page with `compact=True`, it is quieter.
- **To change one thing**, write the field of the theme, here `page_width`, or a rule in `styles`. Both win over the look.
- **A light and a dark theme of one page need the same look**: `DarkTheme(look="label", colors=Colors(primary="#e0a070"))`.

## Your own theme

```python
from ludic.styles import themes

BRAND = themes.LightTheme(
    name="brand",
    colors=themes.Colors(
        primary="#1d4ed8",
        text="#1c1917",
        background="#fdfcf8",
        surface="#f1eee4",
        line="#d6d0bf",
    ),
    fonts=themes.Fonts(primary="Inter, sans-serif", secondary="Inter, sans-serif"),
    headers=themes.Headers(h1="clamp(2rem, 1rem + 3vw, 3.5rem)", weight=600),
    sizes=themes.Sizes() * 0.9,
    rounding=themes.Rounding() * 2,
    page_width="80rem",
    styles={
        "thead th": {"text-transform": "uppercase", "font-size": "0.8rem"},
        "h1 + p": {"font-size": "1.35rem"},
    },
)
themes.set_default_theme(BRAND)
```

- Write only what is different. The rest comes from the theme, so `DarkTheme(colors=Colors(primary="#a78bfa"))` stays dark. `card`, `surface` and `line` follow a `background`: cards are white or lighter than a dark page, the other two are stronger tints of it with a little of `primary`. The text follows only if it could not be read there.
- Call `set_default_theme` when the module of the application is imported. For one page, use `Head(theme=...)` or `theme.use(page)`, and for a part of it `theme.use(part)`, which changes only what components read from `self.theme`.
- `style_plain_elements=False` in a theme or in `Head` turns the look of plain elements off, for a project with its own CSS for them.
- Give every theme its own `name`.
- Write `themes.CodeBlock`, `themes.Header` and so on, because the catalog has components with the same names.
- A theme can be created in a request, for example with a color of a customer.

## What the fields change

| Field | Changes |
|---|---|
| `colors.primary` | links, `code` and `ButtonPrimary` |
| `colors.secondary`, `success`, `info`, `warning`, `danger` | the buttons and messages with these names |
| `colors.text`, `colors.background` | the text and the background of the page |
| `colors.card` | the background of cards, fields and buttons without a color |
| `colors.surface` | the background of boxes and `code` |
| `colors.line`, `colors.mark` | the borders, the background of `mark`. Fields get a stronger shade of it, which can be seen. Another one is `--ludic-field-line` in `styles`, see below |
| `fonts` | `primary` for text, `secondary` for headings, `monospace` for code, `size` |
| `headers` | the sizes `h1` to `h6`, and `weight`, `line_height` and `letter_spacing` of all. `h2=themes.Header("2rem", anchor=True)` adds links to the headings `H2` |
| `layouts` | `sidebar.side_width`, `switcher.threshold`, `grid.cell_size`, `cover.min_height`, `frame.numerator` and others |
| `code` | colors, line numbers and the Pygments `style` of `CodeBlock`, the colors also of `pre` |
| `buttons` | `color` and `background_color` of `button`, `Button` and `ButtonLink` |
| `measure`, `page_width` | the widest a text gets, 70 characters by default, and a page, 64rem |
| `line_height`, `sizes`, `borders`, `rounding` | spacing, borders and corners everywhere |
| `styles` | everything else |

One color such as `primary="#1d4ed8"` is enough. Ludic makes its shades for links, `code` and messages, and they can be read on the backgrounds of the theme. The text on a color is `background` or `text` of the theme, or black or white if neither can be read there. For colors, write hex codes.

`styles` is a dictionary as in a component, or a function of the theme. Its rules win over all of Ludic, also over a `look`. Among each other they are as in CSS: the stronger selector wins, and a later rule only if both are as strong. One class in your own CSS wins over them. In the dark mode, the `styles` of the light theme apply with the values of the dark one.

The type checkers do not know the names of variables such as `--ludic-field-line`. Put them into a value of their own, so that all other names in the rule are still checked:

```python
from typing import Any, cast

from ludic.styles import CSSProperties
from ludic.styles.themes import LightTheme

LINE: CSSProperties = cast(Any, {"--ludic-field-line": "#6b7280"})
THEME = LightTheme(styles={"body": LINE | CSSProperties({"color": "#222"})})
```

## A page for work

`HtmlPage(..., compact=True)` is for a tool where people read lists and work fast, such as a reception or an administration. Spaces are 60 % of those in the theme and headings are smaller, but the text is as large as before, and everything to press is high enough for a finger or a mouse. An `Item` is one line if its list is wide, with the parts of a `Stack` in its note next to each other, and a form with a search field at the start of `main` is larger and as wide as the page. A `Message` without a `Title` is a narrow strip. For a part of a page, give the class to a component: `Stack(..., classes=["compact"])`.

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
                "color": theme.colors.text,
                "background-color": theme.colors.surface,
                "border": f"{theme.borders.thin} solid {theme.colors.line}",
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

## The theme in a CSS file

Every value of the theme is a CSS variable. Its name is the path in the theme with dashes:

```css
.badge {
  color: var(--ludic-colors-background);
  background: var(--ludic-colors-primary);
  padding: var(--ludic-sizes-xxs) calc(var(--ludic-sizes-m) * 2);
  max-width: var(--ludic-measure);
}
```

- They switch with the dark mode, so there is no need for `prefers-color-scheme`.
- Shades such as `darken(1)` have a variable only if the catalog or a component uses them. Use a shade in `styles`.
- A variable does not work in `@media` and in selectors. Write `styles` there, which get the real value.
- The names are in every page with the styles of `Head`, not with `load_styles=False`.

## Change one component

One class is enough to change a component of the catalog, whatever the selectors of Ludic are:

```css
.offer { background: var(--ludic-colors-primary); }
```

`Box("Today only", class_="offer")` has this background. A rule for `.btn` itself also wins over the colors of `ButtonPrimary`, so prefer your own class. For a `select`, write `background-color`, because `background` takes its arrow away.

## Links

Links in a text, a list, a table cell or a message are underlined. Links in `nav`, `header` and `footer`, buttons and cards are not, so put a menu made of `ul` and `li` into `nav`. A class with `"text-decoration": "none"` turns the underline off for its links. Do not do that in texts, because the color alone does not tell a link from the text.
