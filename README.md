<p align="center">
    <img width="600px" src="https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/ludic.png" alt="Ludic Logo">
</p>

[![test](https://github.com/getludic/ludic/actions/workflows/test.yaml/badge.svg)](https://github.com/getludic/ludic/actions) [![codecov](https://codecov.io/gh/getludic/ludic/graph/badge.svg?token=BBDNJWHMGX)](https://codecov.io/gh/getludic/ludic) [![Python 3.14+](https://img.shields.io/badge/Python-3.14+-blue)](https://www.python.org/downloads/) [![Checked with mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](https://mypy-lang.org/) [![Discord Server](https://img.shields.io/badge/discord-ludic-black)](https://discord.gg/7nK4zAXAYC) [![Bluesky](https://img.shields.io/badge/bluesky-getludic-black)](https://bsky.app/profile/getludic.bsky.social)

**Documentation**: https://getludic.dev/docs/

---

Ludic lets you write HTML as typed Python components, so your type checker catches unknown attributes, missing arguments and children that do not belong, before a page ever renders. It only produces HTML: use it with Starlette, FastAPI, Django or any other framework, and with [htmx](https://htmx.org/) when a page needs to be interactive.

```python
from ludic import Attrs, Component
from ludic.html import a, b, p


class LinkAttrs(Attrs):
    to: str


class Link(Component[str, LinkAttrs]):
    def render(self) -> a:
        return a(*self.children, href=self.attrs["to"])


p(t"Hello {b('Stranger')}! Click {Link('here', to='/home')}.").to_html()
# <p>Hello <b>Stranger</b>! Click <a href="/home">here</a>.</p>
```

The `t"..."` is a [template string](https://docs.python.org/3.14/library/string.templatelib.html), new in Python 3.14. It looks like an f-string, but Ludic receives the interpolated values as objects: elements stay elements and any other value is escaped.

Invalid markup is a type error. This is what [mypy](https://mypy-lang.org/) reports with the Ludic plugin:

```python
br("Hello, World!")
# error: Argument 1 to "br" has incompatible type "str"; expected "Never"

div("Test", href="/home")
# error: Unexpected keyword argument "href" for "div"

button("Save", type="sumbit")
# error: Argument "type" to "button" has incompatible type "Literal['sumbit']";
#        expected "Literal['submit', 'reset', 'button']"

Link("here", too="/home")
# error: Unexpected keyword argument "too" for "Link"; did you mean "to"?

Link(div("here"), to="/home")
# error: Argument 1 to "Link" has incompatible type "div"; expected "str"

Link("here")
# error: Missing named argument "to" for "Link"
```

This is not a full HTML validator. Elements such as `p` and `div` accept any children, so mypy does not report a `div` inside a `p`.

## Try It

This is a complete app with one component and one htmx interaction. Save it as `app.py`:

```python
# /// script
# requires-python = ">=3.14"
# dependencies = ["ludic[full]"]
# ///
import uvicorn

from ludic import Attrs, Component
from ludic.html import b, body, button, head, html, script, title
from ludic.types import NoChildren
from ludic.web import LudicApp

app = LudicApp()


class CounterAttrs(Attrs):
    count: int


class Counter(Component[NoChildren, CounterAttrs]):
    def render(self) -> button:
        count = self.attrs["count"]
        return button(
            t"Clicked {b(count)} times",
            hx_get=f"/counter/{count + 1}",
            hx_swap="outerHTML",
        )


@app.get("/")
def index() -> html:
    return html(
        head(title("Counter"), script(src="https://unpkg.com/htmx.org@2.0.11")),
        body(Counter(count=0)),
    )


@app.get("/counter/{count:int}")
def counter(count: int) -> Counter:
    return Counter(count=count)


if __name__ == "__main__":
    uvicorn.run(app)
```

Run it with [uv](https://docs.astral.sh/uv/), which installs the dependencies, and Python 3.14 if you do not have it:

```
uv run app.py
```

Open http://127.0.0.1:8000 and click the button. Each click requests `/counter/<n>` and htmx replaces the button with the returned HTML. The page and the response use the same component.

Now rename `hx_swap` to `hx_swp` and check the file:

```
uvx --python 3.14 --with "ludic[full]" mypy app.py
# app.py:22: error: Unexpected keyword argument "hx_swp" for "button"; did you mean "hx_swap"?
```

---

*"I've just composed my first `PageLayout` component and I have no words!"*

– Igor Davydenko

---

## Installation

Ludic 1.x requires Python 3.14+. On Python 3.12 and 3.13, pip installs Ludic 0.5.x, which uses f-strings instead of t-strings.

```
pip install ludic           # renders HTML, has a single dependency
pip install "ludic[full]"   # adds Starlette, uvicorn, form parsing and code highlighting
```

To start from a project template instead, run `uvx cookiecutter gh:getludic/template` and follow the [Getting Started guide](https://getludic.dev/docs/getting-started).

For type checking, use mypy 2.0 or newer, which understands t-strings, and enable the plugin in `pyproject.toml`. Without it, mypy checks HTML elements but not the attributes of your own components:

```toml
[tool.mypy]
plugins = ["ludic.mypy_plugin"]
```

pyright and ty work without configuration but report less. See [what each type checker reports](https://getludic.dev/docs/#type-checking) and how to make them check more.

## Use It With Your Framework

**[Starlette](https://getludic.dev/docs/web-framework)**: `LudicApp` from the example above is a thin wrapper around Starlette. It adds typed form parsing and class-based endpoints.

**[FastAPI](https://getludic.dev/docs/integrations#fastapi)**: set the route class and return elements from your endpoints. Install `ludic[fastapi]`.

```python
from fastapi import FastAPI

from ludic.contrib.fastapi import LudicRoute
from ludic.html import p

app = FastAPI()
app.router.route_class = LudicRoute


@app.get("/")
async def homepage() -> p:
    return p("Hello, World!")
```

**[Django](https://getludic.dev/docs/integrations#django)**: wrap the element in a response. Install `ludic[django]`.

```python
from django.http import HttpRequest

from ludic.contrib.django import LudicResponse
from ludic.html import p


def index(request: HttpRequest) -> LudicResponse:
    return LudicResponse(p("Hello, World!"))
```

**Anything else**: `element.to_html()` returns a string, which every framework can send as a response.

## What Else Is Included

- **[htmx](https://getludic.dev/docs/htmx)**: typed `hx_*` attributes on every element and typed response headers. The [examples](https://getludic.dev/examples/) reimplement patterns from htmx.org, such as click to edit, infinite scroll and bulk update.
- **[Strict components](https://getludic.dev/docs/components#strict-components)**: declare the exact types and order of the children, for example a table that needs a head and a body.
- **[Escaping](https://getludic.dev/docs/components#using-t-strings)**: text is escaped by default. Mark trusted markup explicitly with `Safe` from `ludic.types`.
- **[Styles](https://getludic.dev/docs/styles) and [themes](https://getludic.dev/docs/themes)**: components can declare their own CSS with typed properties and read colors, fonts and sizes from a theme.
- **[Catalog](https://getludic.dev/catalog/)**: optional ready-made components for pages, forms, tables, navigation and typography, and responsive layouts based on the book [Every Layout](https://every-layout.dev/).
- **[Web components](https://getludic.dev/docs/components#custom-html-elements)**: describe a custom element with a typed class, or [generate the classes](https://getludic.dev/docs/components#generating-classes-from-a-manifest) from a Custom Elements Manifest (experimental).

CSS properties are typed, so your editor completes them:

<p align="center">
    <img width="600px" src="https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/quick-demo.gif" alt="Editor completing CSS properties in a Ludic component">
</p>

## Pre-Rendering

A function decorated with `prerender` runs only for the first values of each combination of types, where `None`, `True`, `False` and empty values count as types of their own. Ludic remembers its static HTML, and later calls only fill in the values, escaped as usual:

```python
from ludic import Blank, prerender
from ludic.html import b, button, table, td, tr
from ludic.types import ComplexChildren


@prerender
def Name(name: str) -> b:
    return b(name, class_="name")


@prerender
def PersonRow(id: int, name: str, active: bool) -> tr:
    return tr(
        td(Name(name)),
        td("Active" if active else "Inactive"),
        td(button("Delete", hx_delete=t"/people/{id}")),
    )


@prerender
def PeopleTable(rows: ComplexChildren) -> table:
    return table(rows, class_="people")


people = [(1, "Ada", True), (2, "<Bob>", False)]
PeopleTable(Blank(*(PersonRow(*person) for person in people))).to_html()
```

Use it for functions that render many times, such as the rows of a long table or cards made of catalog components. Measured with [our benchmarks](https://github.com/getludic/ludic/tree/main/benchmarks) on one computer, in µs:

| | Without | With `prerender` | Jinja2 |
|---|--:|--:|--:|
| Table with 1,000 rows | 6,013 | 1,015 | 1,878 |
| 20 cards from the catalog | 400 | 33 | 62 |
| Page with a form of 10 fields | 57 | 24 | 23 |

Do not use it everywhere. A single small element such as `b(name)` gets slower, a wrapper around content rendered elsewhere gains nothing, and the first run costs 20 to 90 times as much as a normal one.

The function gets the values only to place them. `if value`, `value is None` and `isinstance(value, str)` work, and a value can go into a t-string or another component. Everything else raises a `TypeError` that names the parameter:

- **Compare, format or change values outside.** Pass `is_admin=role == "admin"` or `price=f"{price:.2f}"`, not the role or the number. f-strings do not work inside. Attributes typed as `str`, such as `id` and `href` of `a`, do not accept t-strings in type checkers, so pass their finished text too.
- **Values** are `str`, `int`, `float`, `bool`, `None`, `Safe` and elements. Pass more elements as `Blank(*elements)`; `*children` and `**attrs` are not supported.
- **Components that look at their content** raise too, for example `Link` without `external=True` or `external=False`, headings with an anchor, or a component that reads `self.context`. Themes work, but create them once and not for every page.
- **Never read inside what can change without being a parameter**, such as a global variable, a setting or a file. The first content stays in the HTML **without any error**, for all users. Only clocks, random numbers and context variables are detected. For the same reason, do not translate, log or count inside.

## Comparison

Here is how Ludic compares to other ways of producing HTML in Python, as of December 2026:

| | Ludic | [htpy](https://htpy.dev/) | [FastHTML](https://fastht.ml/) | [tdom](https://github.com/t-strings/tdom) | [Jinja2](https://jinja.palletsprojects.com/) |
|---|---|---|---|---|---|
| How you write HTML | Python calls and t-strings | Python calls, children in `[]` | Python calls | HTML inside t-strings | Template files |
| Attributes a type checker verifies | Names and values, per element | Values, against one type for all attributes | Values of htmx attributes | None | None |
| Children a type checker verifies | Void, text-only and some container elements, your components | Void elements | None | None | None |
| Web framework | Optional: Starlette, FastAPI, Django or none | Any | Its own, built on Starlette | Any | Any |
| Python | 3.14+ (3.12+ with 0.5.x) | 3.11+ | 3.11+ | 3.14+ | 3.7+ |

The others are a better fit in some cases:

- **htpy** supports older Python versions, needs no type checker plugin, and can stream a page or render it asynchronously. Components are plain functions, so a type checker verifies their arguments too.
- **FastHTML** is a complete web framework rather than a library you add to one.
- **tdom** lets you write real HTML syntax instead of Python calls. Its authors describe it as pre-alpha.
- **Jinja2** keeps templates in files that people who do not write Python can edit, and most Python web frameworks support it.

## More Examples

- [Examples with a live demo](https://getludic.dev/examples/) and [their source](https://github.com/getludic/ludic/tree/main/examples/)
- [Source of the catalog](https://github.com/getludic/ludic/tree/main/ludic/catalog)
- [Source of getludic.dev](https://github.com/getludic/web), which is written with Ludic
- [ludic-slides](https://github.com/getludic/ludic-slides/blob/main/ludic_slides/components.py), a small project that renders slides in the browser

## Upgrading From 0.5

Ludic 1.0 replaced f-strings and `FormatContext` with t-strings and requires Python 3.14+. Change `f"` to `t"` wherever a string contains an element:

```python
div(f"Hello {b('World')}")  # 0.5
div(t"Hello {b('World')}")  # 1.x
```

An f-string left behind does not fail. It renders the markup as escaped text.

## Coding Agents

The repository contains [skills for coding agents](https://github.com/getludic/ludic/blob/main/skills/README.md) that describe how to write Ludic components and web apps. The documentation is also available as [llms.txt](https://getludic.dev/llms.txt).

## Contributing

Contributions are welcome, see the [contribution guide](https://github.com/getludic/ludic/blob/main/CONTRIBUTING.md).

- [GitHub Issues](https://github.com/getludic/ludic/issues): report a bug.
- [GitHub Discussions](https://github.com/getludic/ludic/discussions): request a feature.
- [Discord](https://discord.gg/7nK4zAXAYC): get support and share ideas.
- [Bluesky](https://bsky.app/profile/getludic.bsky.social): news about Ludic.
