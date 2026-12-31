# Charts, icons and drawings

## A chart

```python
from ludic import catalog as c

c.BarChart({"Mon": 40, "Tue": 75, "Wed": 100})
c.BarChart({"Jan": {"2025": 4930, "2026": 4570}}, format="{:,} kWh")
c.BarChart({"School": 37, "Fire station": 24}, kinds={"Fire station": "danger"})
```

- Names with up to five characters are below columns, longer ones make rows. So write `Jan` for twelve months.
- A name has one number, or up to three. The last one has the main color, the others are gray, and a legend is there. `None` has no bar.
- `format` is also a function: `format=lambda x: f"€{x:,}"`. `kinds` marks the bar and its number.
- One value of a known total, such as in a card, is `meter(value=37, max=40)` from `ludic.html`.

## Drawings

`ludic.svg` has the elements of SVG. Values are escaped, so never write a drawing in `Safe`. Names have `_` instead of `-`, and also before a capital letter: `stroke_width` is `stroke-width`, `view_box` is `viewBox`.

An icon:

```python
from ludic import svg
from ludic.html import button


def CheckIcon() -> svg.svg:
    return svg.svg(
        svg.path(d="M5 12l5 5L20 7"),
        view_box="0 0 24 24",
        width=20,
        height=20,
        fill="none",
        stroke="currentColor",
        stroke_width=2,
        aria_hidden="true",
    )


button(CheckIcon(), " Save")
```

`currentColor` is the color of the text around it. `aria_hidden` hides the icon from screen readers, so put a text next to it.

`script`, `style`, `foreignObject` and elements that animate are not there, because they can run code. Move things with CSS.
