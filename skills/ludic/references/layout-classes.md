# Classes for spacing, alignment and variants

Plain elements have a space between them without any class. These classes are for the layouts of the catalog and for exceptions. Pass them in `classes=[...]` to a component of `ludic.catalog` or to an element. They need the styles of `HtmlPage` and `Head`, so they do nothing with `Head(load_styles=False)`.

```python
from ludic.catalog.layouts import Box, Cluster, Stack
from ludic.html import p

Box(
    Stack(p("One"), p("Two"), classes=["small"]),
    Cluster("Left", "Right", classes=["justify-space-between"]),
    classes=["invert", "no-border"],
)
```

## Variants of one component

| Component | Classes |
|---|---|
| `Stack` | `tiny`, `small`, `large`: the space between children. `recursive`: also between nested elements |
| `Box` | `small`, `large`: the padding. `transparent`: no border and background. `invert`: light text on a dark background |
| `Cluster` | `small`, `large`: the gap. `centered`, `flex-end`: the position of the children |
| all buttons and `ButtonLink` | `small`, `large`: the size |

## For any element

They have `!important`, so they win over the styles of the component. These are all of them, similar names from other libraries do not exist.

| Classes | CSS |
|---|---|
| `text-align-left`, `text-align-center`, `text-align-right` | `text-align` |
| `justify-start`, `justify-center`, `justify-end`, `justify-space-between`, `justify-space-around`, `justify-space-evenly` | `justify-content` |
| `align-start`, `align-center`, `align-end` | `align-items` |
| `no-padding`, `no-inline-padding`, `no-block-padding` | no `padding`, or only at the sides, or above and below |
| `no-margin`, `no-inline-margin`, `no-block-margin` | no `margin`, in the same way |
| `no-border` | no `border` and no rounded corners |
| `no-border-radius` | no rounded corners |

- An element with a class of your own has no space between its children, except for paragraphs, and a plain `form` in it has none either. Put the children into `Stack`, and fields into `Form` with `InputField`.
- `main` with only plain elements has the space around the page. Do not add `padding` to `body`.

For anything else, write a component with its own `classes` and `styles`:

```python
from ludic.catalog.layouts import Grid
from ludic.html import style


class Gallery(Grid):
    classes = ["grid", "gallery"]
    styles = style.use(lambda theme: {".gallery": {"grid-gap": theme.sizes.xs}})


Gallery("One", "Two")
# → <div class="grid gallery">OneTwo</div>
```

`styles` of the parent stay, because they belong to its class `grid`. To change the width of the columns of every `Grid`, the sidebar or the point where `Switcher` switches, set `layouts` in the theme.
