---
name: ludic-components
description: >-
  Build typed, React-like HTML components in Python with Ludic — uses PEP 750
  t-strings (Python 3.14+) and pairs with htmx. Use this skill whenever the
  user is writing or modifying Ludic component code: subclassing Component or
  ComponentStrict, declaring Attrs TypedDicts, composing HTML elements from
  ludic.html (div, a, html, head, body, table, form, ...), mixing markup with
  interpolation via t"...", reaching for catalog widgets (Table, PageLayout,
  Form, Button, Navigation), wiring htmx attributes (hx_get, hx_post,
  hx_target, hx_swap) on elements, defining Themes or CSS styles on
  components, or anything involving the trusted-vs-untrusted (Safe) content
  boundary. Also trigger on questions about why mypy is flagging a
  component's children/attrs. Prefer this skill even when the user does not
  explicitly say "Ludic" — the import `from ludic ...` or any usage of
  t-strings to build HTML is a strong signal. For building endpoints,
  request handling, FastAPI/Django integration, or URL generation, use the
  companion `ludic-web` skill instead.
metadata:
  type: framework-guide
  framework: ludic
  version: "1.x"
---

# Ludic Components

For wiring components into a web app (endpoints, request handling, URL generation, framework integrations), use the companion `ludic-web` skill.

## Check the Ludic version first

Look at the project's dependencies (`pyproject.toml`, the lock file) before writing code:

- **Ludic 1.x** (Python 3.14+): text mixed with elements is a t-string, `t"..."`. Everything in this skill is written for 1.x.
- **Ludic 0.5.x** (Python 3.12 and 3.13): t-strings do not exist yet, so the same code uses f-strings, `p(f"Hello {b('World')}!")`. Ludic 0.5 renders the elements inside these f-strings correctly. The rest of the API is the same, apart from features added in 1.x.

## Mental model

Three layers, top to bottom:

1. **HTML elements** in `ludic.html` (`div`, `a`, `html`, `head`, `body`, `table`, `form`, ...). Each element has a typed signature describing its allowed children and attributes (e.g. `br()` accepts no children; `html(...)` requires `head` as the first child, `body` as the second).
2. **Components** in `ludic.components` — `Component[TChildren, TAttrs]` and the variadic `ComponentStrict[*TChildrenArgs, TAttrs]`. You subclass these and implement `render()`, which returns an element tree. Components are the unit of reuse and can carry CSS via class-level `classes` and `styles` declarations and read the current `Theme` via `self.theme`.
3. **Catalog** in `ludic.catalog` — opinionated widgets built on top of the core: layouts (`PageLayout`, `Stack`, `Cluster`, `Sidebar`), forms (`Form`, `FormField`), tables (`Table`, `TableHead`, `TableRow`), navigation, typography, buttons, messages, etc.

`.to_html()` renders the whole tree to a single HTML string.

## The two things that surprise people

### 1. Use t-strings, not f-strings

Code that mixes HTML elements with interpolated text uses **t-strings** (PEP 750), not f-strings:

```python
from ludic.html import b, div

# correct — v1.x
div(t"Hello {b('World')}!")

# wrong — f-strings eagerly stringify b(...), losing escaping and child-tracking
div(f"Hello {b('World')}!")
```

Conversions and format specs work like in an f-string, and t-strings can be nested:

```python
from ludic.html import b, p

p(t"Total: {1234.5:,.2f}").to_html()
# → '<p>Total: 1,234.50</p>'

greeting = t"Hello {b('World')}"
p(t"{greeting}, it is {'late'!r}").to_html()
# → "<p>Hello <b>World</b>, it is 'late'</p>"
```

The result of a conversion or a format spec is always escaped text, even for an element or a `Safe` value. Do not write `{element!s}`, it shows the tags as text. Elements and nested t-strings have no format specs, so `{b('x'):>10}` raises a `TypeError`; format the value inside instead: `{b(t"{value:>10}")}`.

Attributes with free text accept t-strings too (Ludic 1.5 and newer; in older versions they render, but type checkers report them). Each value is escaped, and `None` becomes the text `None` like in an f-string:

```python
from ludic.html import a

person_id = 7
a("Profile", href=t"/people/{person_id}", id=t"person-{person_id}").to_html()
# → '<a href="/people/7" id="person-7">Profile</a>'
```

These still need a `str`, for example an f-string: values in `style` and in the list `classes` (`class_=t"..."` works) and attributes with a fixed set of values, such as `type`. Prefer f-strings for attributes in functions with `@compiled`: a t-string gives the same HTML, but its element renders at the normal speed.

### 2. The trusted/untrusted content boundary

Everything is HTML-escaped by default. To opt out, wrap the content in `Safe`:

```python
from ludic.html import div
from ludic.types import Safe

div("Hello <b>World</b>").to_html()
# → '<div>Hello &lt;b&gt;World&lt;/b&gt;</div>'   (escaped — safe default)

div(Safe("Hello <b>World</b>")).to_html()
# → '<div>Hello <b>World</b></div>'              (raw — you take responsibility)
```

Only use `Safe` for content you control or have sanitized. **Never wrap user input in `Safe`**, that is an XSS hole. There's also `JavaScript(Safe)` for inline JS bodies.

Ludic also speaks the `__html__` protocol used by MarkupSafe, Jinja2 and Django, in both directions:

- A child that implements `__html__` (`markupsafe.Markup`, Django's `mark_safe(...)` result) is trusted like `Safe` and written as it is. This applies to children only; attribute values are escaped unless they are `Safe`.
- Every element and `Safe` string implements `__html__`, so `{{ component }}` in a Jinja2 or Django template renders the markup instead of escaping it. In Django this needs a Ludic version newer than 1.5.0, older ones need `{{ component|safe }}`. Write it only between tags: quotes are not escaped, so inside of an attribute it can break out. Use `{{ component|force_escape }}` there.
- `str(component)` is markup for those libraries too, but Ludic escapes it as a child and in attributes. Pass the component itself. Text joined with it (`f"{component}{name}"`) is a plain string and gets escaped everywhere.

Elements also implement `_repr_html_`, so a notebook cell that ends with an element displays the rendered HTML.

## Writing a component

Two component classes:

- `Component[TChildren, TAttrs]` — accepts a variable number of children all of one type, plus a single `TAttrs` TypedDict for attributes.
- `ComponentStrict[*TChildrenArgs, TAttrs]` — uses a `TypeVarTuple` to enforce an exact positional sequence of child types (e.g. "exactly one `TableHead` followed by zero-or-more `TableRow`").

```python
from typing import override
from ludic import Attrs, Component
from ludic.html import a

class LinkAttrs(Attrs):
    to: str

class Link(Component[str, LinkAttrs]):
    classes = ["link"]                      # CSS classes added to the rendered root
    styles = {"a.link": {"color": "blue"}}  # collected by the style system

    @override
    def render(self) -> a:
        return a(
            *self.children,
            href=self.attrs["to"],
            style={"color": self.theme.colors.primary},
        )
```

To render several elements without a wrapping element, return `Blank(...)` from `render()`. It renders only its children and escapes text like any other element.

A few rules the Ludic mypy plugin enforces — make sure your app's `pyproject.toml` (or `mypy.ini`) has `plugins = ["ludic.mypy_plugin"]`, otherwise mypy does not check the attributes passed to components (see [Check your work](#check-your-work)):

- The generic parameters on `Component[...]` / `ComponentStrict[...]` synthesize `__init__`, so call sites get checked against `TChildren` and `TAttrs`. This also works through your own base classes, generic or not: with `class BaseCard(Component[AnyChildren, TAttrs])`, the attributes of `class LinkCard(BaseCard[LinkCardAttrs])` are checked. An `__init__` you write yourself, also in a base class, is used instead.
- `Attrs` (and the per-element TypedDicts in `ludic.attrs`) describe **allowed** attributes. Unknown attributes are a type error.
- For HTML attribute names that collide with Python keywords or contain dashes, use the Python-side alias: `class_` → `class`, `for_` → `for`, `hx_get` → `hx-get`, etc. The `style=` attribute accepts a dict; `classes=` accepts a list.

- The texts in your own `Attrs` and in `GlobalAttrs` are `str`, so `render()` can use them as such, and type checkers report a t-string passed to them. If a component only passes its attributes on, accept t-strings with the generic form: `class Box(Component[AnyChildren, GlobalAttrsOf[AttrText]])`, both from `ludic.attrs`. Every TypedDict with texts there has one. For your own attribute, write `heading: AttrText`.

### Children

- A list, a tuple or a generator as a child renders its items, also inside of a t-string: `ul(li(item) for item in items)`. In Ludic 1.5 and older, unpack it: `ul(*(li(item) for item in items))`. A `ComponentStrict` gets it as one child.
- `None` renders nothing, but type checkers report it. In Ludic 1.5 and older, it renders as the text `None`. `False` renders as the text `False`. For an optional child, write `error or ""` or `p(error) if error else ""`.

### Attributes and styles from a helper or a variable

Give attributes that you unpack with `**` a type from `ludic.attrs`, also as the return type of a function. A `dict[str, str]` is an error, because its values do not fit all attributes. ty and Ludic 1.4 or older report it dozens of times. A `dict[str, Any]` is not checked.

```python
from typing import Unpack

from ludic.attrs import GlobalAttrs, InputAttrs
from ludic.catalog.forms import InputField
from ludic.html import input, td
from ludic.styles.types import CSSProperties


def error_attrs(name: str, error: str | None) -> GlobalAttrs:
    if not error:
        return {}
    return {"aria_invalid": "true", "aria_describedby": f"{name}-error"}


email = input(name="email", **error_attrs("email", "Required"))


# Accepts and checks every attribute of an input
def form_input(label: str, **attrs: Unpack[InputAttrs]) -> InputField:
    return InputField(label=label, **attrs)


phone = form_input("Phone", name="phone", type="tel")

WRAP: CSSProperties = {"white-space": "pre-wrap"}
cell = td("text", style=WRAP)
```

`GlobalAttrs` has what every element accepts: `id`, `class_`, `hx_*`, `aria_*` and others. Use the type of the element, such as `InputAttrs`, only when the helper returns its own attributes, and then pass all of them in it: next to `name="email"`, mypy reports `**` of an `InputAttrs` as a second `name`.

### ARIA attributes

Elements accept the WAI-ARIA 1.2 attributes as `aria_*`. Pass the states as strings, `aria_invalid="true"` or `aria_expanded="false"`, never as `True` or `False`, because `False` leaves the attribute out. In Ludic 1.3 and older, mypy knows only some of them; pass the others as `attrs={"aria-invalid": "true"}`.

## Custom HTML elements (web components)

To use a web component such as `<md-outlined-button>`, subclass `Element` (not `Component`), set `html_name` to the tag, and list the attributes in a TypedDict.

```python
from typing import Literal

from ludic.attrs import GlobalAttrs
from ludic.elements import Element
from ludic.html import div, span
from ludic.types import AnyChildren


class MdButtonAttrs(GlobalAttrs, total=False):
    disabled: bool
    href: str
    trailing_icon: bool
    touch_target: Literal["none", "wrapper"]


class MdOutlinedButton(Element[AnyChildren, MdButtonAttrs]):
    html_name = "md-outlined-button"


button = MdOutlinedButton("Next", span("→", slot="icon"), trailing_icon=True)
assert button.to_html() == (
    '<md-outlined-button trailing-icon="trailing-icon">'
    'Next<span slot="icon">→</span></md-outlined-button>'
)

div(t"Continue: {button}")  # works like any other element
```

- **Attribute names:** underscores become dashes, so `trailing_icon` renders as `trailing-icon`. Pass a name that is not a Python identifier or must keep its underscores through `attrs`, e.g. `attrs={"@click": "next"}`. mypy does not check the names in `attrs`.
- **Global attributes:** inherit from `GlobalAttrs` to accept `id`, `class_`, `slot`, `hx_get`, `on_click` and the others. Inherit from `Attrs` to accept only your own.
- **Values:** `True` renders the attribute, `None`, `False` and `""` leave it out. `lang=""` and `title=""` are rendered, see [Empty attribute values](#empty-attribute-values). When the element expects the text `true` or `false`, declare `Literal["true", "false"]`. Pass JSON as `json.dumps(...)`, because a dict renders as CSS declarations.
- **Children:** use `NoChildren` from `ludic.types` for an element without children. Do not set `void_element`, because custom elements always need a closing tag.
- **Type checking:** for type checkers other than mypy, also define `__init__` the way the elements in `ludic.html` do.

Ludic renders only the tag. Load the JavaScript that defines the element with `script(type="module", src="...")`.

### Generating elements from a manifest

For a library with a Custom Elements Manifest (`custom-elements.json`), such as Web Awesome, Shoelace or Material Web, download the manifest of the version the project uses and generate a module from it:

```bash
python -m ludic.contrib.cem custom-elements.json webawesome.py
```

`<wa-button with-caret>` becomes the class `WaButton` with the keyword argument `with_caret`, documented from the manifest.

- **Experimental:** the command and the shape of the generated code may change in a minor release.
- **Do not edit the generated module.** Run the command again after upgrading the library or Ludic.
- **`Unmapped` attributes:** the manifest does not say precisely which values they accept. The docstring shows the original TypeScript type.
- **Attributes without a keyword argument** are listed in the docstring of the class. Pass them through `attrs`.

## Empty attribute values

An attribute with the value `None`, `False` or `""` is not rendered, so `class_="active" if active else ""` leaves the attribute out. An empty string is rendered only where the HTML Standard gives it a meaning of its own:

| Attribute | Meaning of `""` |
| --- | --- |
| `sandbox` of `iframe` | apply all restrictions |
| `alt` of `img` and `area` | decorative image, link already described by another area |
| `value` of `option` | submit an empty value instead of the text |
| `value` of `input` with the type `checkbox`, `radio`, `submit` or `reset` | submit an empty value instead of `on`, no label on the button |
| `download` of `a` and `area` | download without suggesting a file name |
| `lang` of any element | unknown language, not the one of the parent |
| `title` of any element | no tooltip, not even the one of the parent |

- To leave one of these out, do not pass it: `iframe(src=url, **({"sandbox": "allow-forms"} if untrusted else {}))`. `None` leaves it out too, but type checkers report it because the attributes are not typed to accept `None`.
- `None` is also left out in `attrs`, `dataset`, `classes` and `style`. Unlike `None`, `False` renders as `false` in `hx_*` attributes, e.g. `hx_boost=False`.
- Every other empty attribute is left out, also in `attrs` and `dataset`. Use `True` for an attribute that only has to be present and write other values out, such as `crossorigin="anonymous"` or the URL of the current page in `href` and `hx_get`.
- Ludic 1.3 and older render `None` as the text `None`, so do not pass it there. They also leave out every empty attribute, so `iframe(sandbox="")` is not sandboxed. On those versions pass a token that keeps the other restrictions, such as `sandbox="allow-forms"`.

## htmx attributes on elements

htmx attributes are exposed as `hx_*` keyword arguments on every element with `GlobalAttrs`:

```python
from ludic.html import button

button(
    "Load more",
    hx_get="/items?page=2",
    hx_target="#items",
    hx_swap="beforeend",
)
```

The `ludic-web` skill covers the endpoint side, including how to generate the URLs you pass to `hx_get` / `hx_post` safely.

### Moving to htmx 4

`Body(htmx_enabled=True)` loads htmx 2. To move a page to htmx 4, set `htmx_version="4.0.2"` or another 4.x version, and fix these first, because the page renders the same but behaves differently:

- **`hx_disable` no longer protects untrusted HTML.** In htmx 4 it names the elements to disable during a request, so htmx attributes inside the wrapped HTML become active. Its replacement is `hx_ignore=True`, which htmx 2 does not know, so set both while you support both versions. Never pass `hx_ignore=False`: htmx ignores the element whatever the value is. Sanitize untrusted HTML in any case.
- **Confirmations can disappear.** Children no longer inherit attributes, so with `hx_confirm` on a table body, the delete buttons in its rows delete **without asking**. Set `hx_confirm` on each button, or mark the parent's attribute with `:inherited`. The same goes for `hx_target`, `hx_swap`, `hx_boost`, `hx_headers` and the others.
- **`hx_disabled_elt` has no effect.** Its new name is `hx_disable`, e.g. `hx_disable="this"`. Rename the old `hx_disable` to `hx_ignore` first.
- **Boosted links follow the default swap**, which `Head` sets to `outerHTML`. Without `hx_swap`, they swap `innerHTML` in htmx 2 whatever the default is. In htmx 4, a link with `hx_boost` replaces its `hx_target`, or even the `body` when it gets a fragment instead of a whole page. Add `hx_swap="innerHTML"` to such links.
- **Error responses are swapped** into the page, including 4xx and 5xx.
- **Events and some headers changed.** For example, `htmx:beforeRequest` is now `htmx:before:request`, and `HX-Trigger-After-Swap` has no effect.

Names with a colon go through `attrs`, which mypy does not check:

```python
from ludic.html import button, div, tbody, td, tr
from ludic.types import Safe

sanitized_html = "<p>Already sanitized</p>"

# htmx 2 and 4: htmx leaves the content alone
div(Safe(sanitized_html), hx_disable=True, hx_ignore=True)

# htmx 2 and 4: every button in the table asks first
tbody(
    tr(td(button("Delete", hx_delete="/people/1"))),
    hx_confirm="Are you sure?",
    attrs={"hx-confirm:inherited": "Are you sure?"},
)
```

To keep the htmx 2 inheritance and error handling for a whole page, configure them in `Head`. A custom `htmx_config` replaces Ludic's default, so repeat the default swap for both versions:

```python
from ludic.catalog.pages import Head

Head(
    htmx_config={
        "defaultSwapStyle": "outerHTML",  # htmx 2
        "defaultSwap": "outerHTML",  # htmx 4
        "implicitInheritance": True,
        "noSwap": [204, 304, "4xx", "5xx"],
    }
)
```

This does not bring back the old `hx_disable`. The [htmx migration guide](https://four.htmx.org/docs#migrating-from-htmx-2x-to-4x) lists all changes.

## Catalog: prefer it to raw HTML

Before composing a layout out of `div`s, check `ludic.catalog`:

- `catalog.pages` — `HtmlPage`, `Head`, `Body`: a whole HTML document, see [What a page contains](#what-a-page-contains). `Head(dark_theme=...)` and `ColorSchemeToggle` add a dark mode (see [Theming and styles](#theming-and-styles)).
- `catalog.layouts` — `Stack`, `Box`, `Center`, `Cluster`, `Sidebar`, `WithSidebar`, `Switcher`, `Cover`, `Grid`, `Frame` (adapted from *Every Layout*).
- `catalog.forms` — `Form`, `FormField`, `InputField`, `TextAreaField`, `SelectField` with `Option`, `ChoiceField`, and `create_fields` with `FieldMeta`, which builds form fields from an `Attrs` TypedDict. `create_fields(values, spec=...)` leaves out the fields whose value is missing or `None`; pass `""` for an empty field. The `id` of a field is its `name`; pass `id=` when the page has more fields with that name, and the label follows it. With `FieldMeta(label=None)`, for example in a table, the field has no visible label and screen readers read the name of the attribute; `attrs={"aria_label": "..."}` changes it. In `ChoiceField`, the ids are the values of the choices, or `{id}-{value}` with `id=`. Ludic 1.3 and older do not support `id=` here.
- `catalog.tables` — `Table`, `TableHead`, `TableRow`. The rows wrap their children in `td` or `th`; pass a `td(...)` or `th(...)` to set its attributes. For rows made of `tr`, write the return type as `Table[TableHead, tr]`, because a plain `Table` means `Table[TableHead, TableRow]`.
- `catalog.navigation` — `Navigation` with `NavItem` for a menu (`active=True` marks the current page), `NavBar` for a sticky bar at the top of the page, and `TableOfContents(*page_elements)`, which links to the `H2` headings among the elements.
- `catalog.tabs` — `Tabs` with `Tab(content, label="...")`, which switch without JavaScript.
- `catalog.cards` — `Card`, a framed box for short content; put cards in a `Grid` for responsive columns, and pass `to="/url"` to make a card a link.
- `catalog.typography` — `Paragraph`, `Link`, `Code`, and `CodeBlock`, which takes `language=`, a `label=` such as a file name, and `copy_button=True`.
- `catalog.buttons`, `catalog.messages`, `catalog.loaders`, `catalog.headers`, `catalog.items`, `catalog.lists`, `catalog.quotes`, `catalog.icons`.

### What a page contains

`HtmlPage(Head(title="Items"), Body(...), lang="en")` renders the whole document:

- **The doctype.** `HtmlPage` and the plain `html` element start with `<!doctype html>`. Do not add it.
- **The styles of all imported components**, used on the page or not. A page returned from a handler of `LudicApp` links to them and the app serves them; elsewhere they are in a `<style>` element. `Head(load_styles=False)` leaves them out. Use it when the page has its own stylesheet; catalog components, also the layouts, have no styles then.
- **The htmx script**, only with `Body(..., htmx_version="2.0.4")`.

In `LudicApp`, a middleware that checks the login must let `/_ludic/styles/` through, or the login page has no styles. `LudicApp(link_styles=False)` keeps the styles in every page.

To check the content without the styles, render the component inside the page with `.to_html()`.

### CSS utilities

The styles of `HtmlPage` and `Head` include global utility classes that override the spacing, alignment and borders of catalog components. Pass them in `classes=[...]` on any element or component. Each rule uses `!important`, so it wins over the component's own CSS and the theme. The utilities need the page styles: with `Head(load_styles=False)` they have no effect.

| Classes | CSS they set |
|---|---|
| `text-align-center`, `text-align-right`, `text-align-left` | `text-align` |
| `justify-center`, `justify-end`, `justify-start` | `justify-content` |
| `justify-space-between`, `justify-space-around`, `justify-space-evenly` | `justify-content: space-between`, `space-around`, `space-evenly` |
| `align-center`, `align-end`, `align-start` | `align-items` |
| `no-padding`, `no-inline-padding`, `no-block-padding` | `padding`, `padding-inline`, `padding-block` set to `0` |
| `no-margin`, `no-inline-margin`, `no-block-margin` | `margin`, `margin-inline`, `margin-block` set to `0` |
| `no-border` | `border: none` and `border-radius: 0` |
| `no-border-radius` | `border-radius: 0` |

The names above are the actual classes in `ludic/catalog/pages.py`; there are no `justify-content-center` or `no-padding-inline` aliases.

Some layouts also have modifier classes, passed the same way:

- `Stack`: `recursive` (spacing also between nested elements), `tiny`, `small`, `large` (spacing between children).
- `Box`: `small`, `large` (padding), `transparent` (no border or background), `invert` (dark background with light text; also restyles buttons inside it).
- `Cluster`: `centered`, `flex-end` (horizontal alignment), `small`, `large` (gap).
- `Button` and `ButtonLink`: `small`, `large` (size).

`invert` is a `Box` modifier rather than a global utility, for example `Box("Content", classes=["invert"])`.

## Theming and styles

`Component` subclasses can declare `classes`, added to the root element, and `styles`, collected into the styles of the page.

`self.theme` is the active theme, or the default one if none is in scope. Children see the same theme as the parent rendering them.

For a dark mode, give `Head` a second theme. The page then follows the system setting, and `ColorSchemeToggle` lets the visitor switch and remembers the choice:

```python
from ludic.catalog.pages import Body, ColorSchemeToggle, Head, HtmlPage
from ludic.catalog.typography import Paragraph
from ludic.styles.themes import DarkTheme, LightTheme

page = HtmlPage(
    Head(title="My App", theme=LightTheme(), dark_theme=DarkTheme()),
    Body(ColorSchemeToggle(), Paragraph("Hello!"), htmx_version="2.0.4"),
)
```

Give every theme its own `name`: the URL that `styles_url` links to finds the theme by its name. Put colors in `styles` rather than in inline `style={...}` attributes, because inline styles do not switch with the theme.

In FastAPI and Django, `Head(styles_url="/styles.css")` links to the styles instead of repeating them in every page. Serve them there as the docstring of `Head` shows.

To restyle catalog components, change the theme instead of writing CSS for them. Make your theme the default with `set_default_theme` when the module of the app is imported. `Head(theme=...)` alone changes only the collected CSS; the styles that components compute in `render()`, such as the highlighting in `CodeBlock`, come from the default theme.

```python
from dataclasses import dataclass, field

from ludic.styles import themes
from ludic.styles.types import Color, ColorRange


@dataclass
class BrandTheme(themes.LightTheme):
    name: str = "brand"
    colors: themes.Colors = field(
        default_factory=lambda: themes.Colors(
            primary=ColorRange(["#1e3a8a", "#1d4ed8", "#dbeafe"]),
        )
    )
    layouts: themes.Layouts = field(
        default_factory=lambda: themes.Layouts(
            sidebar=themes.Sidebar(side_width="18rem")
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

What the fields change:

- `colors`: `primary` colors links and `ButtonPrimary`; `secondary`, `success`, `info`, `warning` and `danger` color the button and message variants; `white` is the page background, `dark` the text, `light` the background of default buttons and inline code. A `ColorRange` lists the shades from the darkest to the lightest, and `darken()` / `lighten()` step through them. The color itself is the middle shade, and it is also the color of links. If it has less contrast than 4.5:1 on `white` or `light`, give links another shade: `ColorRange(["#276662", "#4ecdc4", "#dbf5f3"], text="#237a74")` (newer than Ludic 1.5.2).
- Links in a text, such as a paragraph, a list item or a table cell, are underlined (newer than Ludic 1.5.2). Links in `nav`, `header` and `footer`, buttons and linked cards are not. Put a menu made of `ul`, `li` and `a` into `nav`, which screen readers need too. Any class with `"text-decoration": "none"` turns the underline off for its links. Do not turn it off in texts: the color alone does not tell a link from the text around it.
- `fonts`: `primary` for text, `secondary` for headings, `monospace` for code, `size` for the base font size.
- `layouts`: `sidebar.side_width`, `switcher.threshold`, `grid.cell_size`, `cover.min_height` and the other settings of the catalog layouts.
- `code`: the colors, line numbers and Pygments `style` of `CodeBlock`. Import the theme's class through the module, as `themes.CodeBlock`, because the catalog's `CodeBlock` has the same name.
- `buttons`: the `color` and `background_color` of the default `Button` and `ButtonLink`.
- `measure`, `line_height`, `sizes`, `borders`, `rounding` and `headers`, which sets the size of each heading and whether `H1`–`H4` get an anchor.

The [Themes page](https://getludic.dev/docs/themes.md) describes every setting.

## Compiling functions that render many times

`compiled` (not in Ludic 1.4 and older) makes functions built from `ludic.html` elements faster, for example a table with 1,000 rows from 6.0 to 1.1 ms. The HTML stays the same. Use it for module-level functions that render many times, such as table rows. Components, including the catalog, do not get faster inside, and `render()` of a component with `classes` gets slower.

```python
from ludic import compiled
from ludic.html import b, button, table, td, tr


@compiled
def PersonRow(id: int, name: str) -> tr:
    return tr(
        td(b("Name: "), name),
        td(button("Delete", hx_delete=f"/people/{id}")),
        id=f"person-{id}",
    )


table(*(PersonRow(id, name) for id, name in [(1, "Ada"), (2, "<Bob>")]))
```

A warning tells when nothing was compiled and why. `PersonRow.__skipped__` lists the elements that were left out, for example because of `**attrs`.

## A complete worked example

```python
from typing import override
from ludic import Attrs, Component
from ludic.catalog.layouts import Stack
from ludic.catalog.typography import Paragraph
from ludic.html import b, h2

class GreetingAttrs(Attrs):
    name: str

class Greeting(Component[str, GreetingAttrs]):
    classes = ["greeting"]

    @override
    def render(self) -> Stack:
        return Stack(
            h2(t"Hello, {b(self.attrs['name'])}!"),
            Paragraph(*self.children),
        )

# Usage
Greeting("Welcome to Ludic.", name="Ada").to_html()
```

`self.attrs['name']` is HTML-escaped on output, because it is not wrapped in `Safe`. `Stack` handles the vertical spacing.

## Check your work

While you run the code, use `LudicApp(debug=True)` or `python -X dev` (not in Ludic 1.4 and older): a misspelled or renamed attribute gives an `UnknownAttributeWarning` with its file and line. It finds less than mypy. Versions newer than 1.5.1 also give an `AccessibilityWarning` when a whole page is rendered without `lang` or with a form field that has no label, `aria_label`, `aria_labelledby`, `title` or `placeholder`. Prefer a visible label. Fix the page instead of hiding the warning.

Run mypy with the Ludic plugin after writing or changing components, and fix what it reports before you finish:

```toml
# pyproject.toml
[tool.mypy]
plugins = ["ludic.mypy_plugin"]
```

```bash
mypy path/to/your/package
```

Use mypy 2.0 or newer. Older versions do not support t-strings and report each one as `PEP 750 template strings are not yet supported`. Upgrade mypy instead of rewriting the t-strings as f-strings.

mypy with the plugin reports:

- unknown or misspelled attributes on elements and components, and missing required attributes on components;
- children of the wrong type, e.g. text in a `ul` or an element in a `Component[str, ...]`;
- children passed to void elements like `br`;
- documents in the wrong shape: `html` needs `head` and then `body`.

Other type checkers do not run mypy plugins, so they check the attributes passed to a component only if it defines `__init__` with `**attrs: Unpack[YourAttrs]`. The components in Ludic define it. Yours need it only for these type checkers:

- **pyright and Pylance** (the errors shown in VS Code and Cursor) report everything in the list above except the attributes of components without `__init__`.
- **ty** reports wrong children, documents in the wrong shape and wrong attribute values on elements, and wrong or missing attributes on components with `__init__`. It accepts unknown attributes, also on elements, unless the TypedDict in `__init__` is closed: `class CardAttrs(TypedDict, closed=True)` with `TypedDict` from `typing_extensions`. A TypedDict that inherits from `Attrs` or `GlobalAttrs` cannot be closed. In Ludic 1.3 and older ty reports every attribute passed to a component, even in valid code. Upgrade Ludic instead of changing the code.
- **ty and pyright** report an attribute that may be passed twice, e.g. `div(id="x", **self.attrs)` with `GlobalAttrs`, because Python raises `TypeError` when `self.attrs` contains `id`. Merge the attributes first: `attrs: GlobalAttrs = {**self.attrs, "id": "x"}` and then `div(**attrs)`.
- **Pyrefly** reports only unknown attributes on elements.

Run mypy even when the editor shows no errors.

## When in doubt

- The [Ludic docs](https://getludic.dev/docs/) cover the public API end-to-end.
- The [catalog source](https://github.com/getludic/ludic/tree/main/ludic/catalog) shows idiomatic component patterns.
- The [examples folder](https://github.com/getludic/ludic/tree/main/examples) shows real components used in htmx patterns (click-to-edit, infinite scroll, lazy loading, inline validation, ...).
