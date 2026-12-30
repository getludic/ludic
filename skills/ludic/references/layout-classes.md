# Values of layouts, and classes for the rest

Layouts of the catalog take their values where you use them:

```python
from ludic.catalog.layouts import Cluster, Frame, Sidebar, Stack, WithSidebar
from ludic.html import b, h2, img, p

top = Cluster(h2("Order 7"), b("€890"), justify="space-between", wrap=False)
order = Stack(top, p("Paid on Monday."), gap="s")
picture = Frame(img(src="/bike.jpg", alt="Bike"), ratio="1/1")

WithSidebar(order, Sidebar(picture), side_width="20rem")
```

| Component | Attributes |
|---|---|
| `Stack` | `gap` |
| `Cluster` | `gap`, `justify`, `align`, `wrap` |
| `WithSidebar` | `side_width`, `content_min_width` (if less is left, the content goes below), `gap`, `align`, `wrap` |
| `Switcher` | `threshold` (narrower, the children are below each other), `gap`, `align` |
| `Grid` | `columns` (at most; an empty one stays), `cell_size` (no cell is narrower, so there are fewer on a phone), `gap`. Three numbers next to each other on a phone: `columns=3, cell_size="5rem"` |
| `Reel` | `item_width`, `gap`, and an `aria_label` for screen readers |
| `Frame` | `ratio` |
| `Cover` | `min_height` |
| `Center` | `max_width`. A page does not need it, `page_width` of the theme limits `main` |
| `Box`, `Band` | `padding`, `invert=True` (light text on a dark background), `transparent=True` (no border and background) |

- `gap` and `padding`: `"none"`, `"xxxxs"`, `"xxxs"`, `"xxs"`, `"xs"`, `"s"`, `"m"`, `"l"`, `"xl"`, `"xxl"`, `"xxxl"`, `"xxxxl"`, or a length such as `"2rem"`.
- `justify` and `align`: the values are the names of the classes below, such as `align="baseline"`.
- To change a default of all layouts, set `layouts` or `sizes` in the theme.

## For any element

Pass them in `classes=[...]`. They have `!important`, so they win over the styles of the component. These are all of them, similar names from other libraries do not exist.

| Classes | CSS |
|---|---|
| `text-align-left`, `text-align-center`, `text-align-right` | `text-align` |
| `justify-start`, `justify-center`, `justify-end`, `justify-space-between`, `justify-space-around`, `justify-space-evenly` | `justify-content` |
| `align-start`, `align-center`, `align-end`, `align-stretch`, `align-baseline` | `align-items` |
| `no-padding`, `no-inline-padding`, `no-block-padding` | no `padding`, or only at the sides, or above and below |
| `no-margin`, `no-inline-margin`, `no-block-margin` | no `margin`, in the same way |
| `no-border` | no `border` and no rounded corners |
| `no-border-radius` | no rounded corners |

- `main` with only plain elements has the space around the page. Do not add `padding` to `body`.
