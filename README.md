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

The `t"..."` is a [template string](https://docs.python.org/3.14/library/string.templatelib.html) ([PEP 750](https://peps.python.org/pep-0750/)), new in Python 3.14. It looks like an f-string, but Ludic receives the interpolated values as objects: elements stay elements and any other value is escaped. See [how to write HTML with t-strings](https://getludic.dev/docs/t-strings).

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

An attribute set to `None` is left out, so you can write `a("Home", href="/", aria_current="page" if active else None)`. So is a child of an element, as in `div(name, p(error) if error else None)`.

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

During development, Ludic also warns when your code runs with an attribute that an element or a component does not have:

```
app.py:12: UnknownAttributeWarning: Badge got an unknown attribute 'sicne'. Did you mean 'since'?
```

It also checks whole pages, but not fragments for htmx: an `AccessibilityWarning` reports a form field without a label and a page without `lang`, because people who use a screen reader need them. A `ChildWarning` reports a child that is in the page as something else than you expect, such as a function that is not called or an element in an f-string. An `InputValueWarning` reports a value that browsers do not show in an `input`, such as a `datetime` with a time zone in `datetime-local`. A `MissingFieldWarning` reports that `create_fields` left out a field because its value is missing or `None`, and a `FormEncodingWarning` that a form without `enctype` sent only the name of a file.

`LudicApp(debug=True)` turns it on. It is also on in pytest, where a missing `lang` is reported only for a page with a title of its own. Elsewhere, for example in FastAPI and Django, use the development mode of Python, `python -X dev` or `PYTHONDEVMODE=1`, or call `ludic.checks.check_attributes()`. In production it is off and costs nothing. It is not a replacement for mypy: `div(foo="x")` can be valid, so in HTML elements it finds only names with one wrong letter, unknown `aria_*` names and names from other libraries, and it does not check data unpacked with `**`. To make your tests fail, add `"error::ludic.checks.LudicWarning"` to `filterwarnings` of pytest. To turn the warnings off there, add `"ignore::ludic.checks.LudicWarning"`.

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
- **Handlers**: in Starlette and FastAPI, a handler returns an element, a t-string or a list of elements, also with a status, as in `return [li("Pen")], 201`. The return type can be a union, such as `Form | RedirectResponse`.
- **[Server-Sent Events](https://github.com/getludic/ludic/blob/main/docs/sse.md)**: stream updates with Starlette's `StreamingResponse` or `sse-starlette` and the htmx 2 SSE extension.
- **Addresses of handlers**: `request.url_path_for(users.detail, name="Who?")` returns `/users/Who%3F`. Path parameters are quoted, so a value always stays in its part of the path. Do not quote it yourself. A parameter can have slashes only if the route allows them, as in `/files/{name:path}`.
- **[Styles](https://getludic.dev/docs/styles) and [themes](https://getludic.dev/docs/themes)**: components can declare their own CSS with typed properties and read colors, fonts and sizes from a theme.
- **[Catalog](https://getludic.dev/catalog/)**: optional ready-made components for pages, forms, tables, navigation and typography, and responsive layouts based on the book [Every Layout](https://every-layout.dev/).
- **[Web components](https://getludic.dev/docs/components#custom-html-elements)**: describe a custom element with a typed class, or [generate the classes](https://getludic.dev/docs/components#generating-classes-from-a-manifest) from a Custom Elements Manifest (experimental).

CSS properties are typed, so your editor completes them:

<p align="center">
    <img width="600px" src="https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/quick-demo.gif" alt="Editor completing CSS properties in a Ludic component">
</p>

## Compiled Functions

Decorate a function that renders many times, such as the row of a long table, with `compiled`:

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

The constants in its source, such as the tags, `"Name: "` and `"Delete"`, are turned into HTML once. Everything else is evaluated in every call, so the HTML is always the same as without the decorator. Measured with [our benchmarks](https://github.com/getludic/ludic/tree/main/benchmarks) on one computer, in µs:

| | Ludic | With `compiled` | Jinja2 |
|---|--:|--:|--:|
| Table with 1,000 rows | 6,042 | 1,143 | 1,897 |
| 20 cards written with elements | 214 | 54 | 63 |
| 50 paragraphs written as t-strings | 181 | 112 | 121 |
| Page with a form | 57 | 33 | 25 |
| 20 cards made of catalog components | 408 | 407 | 63 |

- **Only elements of `ludic.html` get faster.** Components, including those of the catalog, render as usual inside.
- **The method `render` of a component** can be decorated too, but only if the component has no `classes`. With them it gets slower, because Ludic has to add the classes to the finished element.
- **Decorate functions at the top level of a module.** The decorator takes 2 to 3 ms for each when the program starts.
- **You get a warning with the reasons** if nothing was compiled, for example because the source is not available. `PersonRow.__skipped__` lists the elements that were not compiled, such as those with `**attrs`.

## Comparison

Here is how Ludic compares to other ways of producing HTML in Python, as of December 2026:

| | Ludic | [htpy](https://htpy.dev/) | [FastHTML](https://fastht.ml/) | [tdom](https://github.com/t-strings/tdom) | [Jinja2](https://jinja.palletsprojects.com/) |
|---|---|---|---|---|---|
| How you write HTML | Python calls and t-strings | Python calls, children in `[]` | Python calls | HTML inside t-strings | Template files |
| Attributes a type checker verifies | Names and values, per element (ty: only values) | Values, against one type for all attributes | Types of htmx values (mypy: only with `--follow-untyped-imports`) | None | None |
| Children a type checker verifies | Void, text-only and some container elements | Void elements | None | None | None |
| Web framework | Any, with support for Starlette, FastAPI and Django | Any | Its own, built on Starlette | Any | Any |
| Python | 3.14+ (3.12+ with 0.5.x) | 3.11+ | 3.11+ | 3.14+ | 3.7+ |

In Ludic, htpy and FastHTML, mypy also verifies the arguments of your own components. The [full comparison](https://getludic.dev/docs/comparison) shows code in each of these libraries and in Django templates, and which mistakes mypy and ty report.

The others are a better fit in some cases:

- **htpy** supports older Python versions, needs no type checker plugin, and can stream a page or render it asynchronously. Components are plain functions.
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
