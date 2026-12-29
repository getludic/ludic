<p align="center">
    <img width="300" src="https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/ludic.png" alt="Ludic Logo">
</p>

[![PyPI](https://img.shields.io/pypi/v/ludic)](https://pypi.org/project/ludic/) [![Python 3.14+](https://img.shields.io/badge/Python-3.14+-blue)](https://www.python.org/downloads/) [![test](https://github.com/getludic/ludic/actions/workflows/test.yaml/badge.svg)](https://github.com/getludic/ludic/actions) [![codecov](https://codecov.io/gh/getludic/ludic/graph/badge.svg?token=BBDNJWHMGX)](https://codecov.io/gh/getludic/ludic) [![Discord Server](https://img.shields.io/badge/discord-ludic-black)](https://discord.gg/7nK4zAXAYC)

**Documentation**: https://getludic.dev/docs/

---

Ludic lets you write HTML as typed Python components. Your type checker finds unknown attributes, missing arguments and wrong children before a page ever renders. Use it with Starlette, FastAPI, Django or any other framework, and with [htmx](https://htmx.org/) when a page needs to be interactive.

<table>
<tr>
<td>

```python
@app.get("/")
def index() -> HtmlPage:
    return HtmlPage(
        Head(title="Books"),
        Body(
            h1("Books"),
            table(
                thead(tr(th("Title"), th("Year"))),
                tbody(map(BookRow, books), id="books"),
            ),
            form(
                Field("title"),
                Field("year", type="number"),
                button("Add"),
                hx_post="/books",
                hx_target="#books",
                hx_swap="beforeend",
            ),
            htmx_version="2.0.11",
        ),
        lang="en",
    )
```

</td>
<td>

<img width="400" src="https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/books.png" alt="The page in a browser: the heading Books, a table with the titles and years of three books, and a form with the fields Title and Year and the button Add">

The&nbsp;page&nbsp;that&nbsp;this&nbsp;function&nbsp;returns

</td>
</tr>
</table>

There is no template, and you write no CSS and no JavaScript. The whole app is in [Try It](#try-it).

## Components and t-strings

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

The `t"..."` is a [template string](https://docs.python.org/3.14/library/string.templatelib.html) ([PEP 750](https://peps.python.org/pep-0750/)), new in Python 3.14. It looks like an f-string, but elements in it stay elements and any other value is escaped. See [how to write HTML with t-strings](https://getludic.dev/docs/t-strings).

Invalid markup is a type error. This is what [mypy](https://mypy-lang.org/) reports with the Ludic plugin:

```python
br("Hello, World!")
# error: Argument 1 to "br" has incompatible type "str"; expected "Never"

div("Test", href="/home")
# error: Unexpected keyword argument "href" for "div"

button("Save", type="sumbit")
# error: Argument "type" to "button" has incompatible type "Literal['sumbit']";
#        expected "Literal['submit', 'reset', 'button'] | None"

Link("here", too="/home")
# error: Unexpected keyword argument "too" for "Link"; did you mean "to"?

Link(div("here"), to="/home")
# error: Argument 1 to "Link" has incompatible type "div";
#        expected "str | Sequence[str] | Iterator[str]"

Link("here")
# error: Missing named argument "to" for "Link"
```

This is not a full HTML validator. For example, mypy does not report a `div` inside a `p`.

An attribute or a child that is `None` is left out, as in `a("Home", href="/", aria_current="page" if active else None)`.

## Try It

This is the app from the picture. The form adds a book with htmx. Save it as `app.py`:

```python
# /// script
# requires-python = ">=3.14"
# dependencies = ["ludic[full]>=1.6"]
# ///
from typing import Literal

import uvicorn

from ludic import Attrs
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.html import button, form, h1, input, label, table, tbody, td, th, thead, tr
from ludic.web import LudicApp
from ludic.web.parsers import Parser

app = LudicApp()


class Book(Attrs):
    title: str
    year: int


books: list[Book] = [
    {"title": "Emma", "year": 1815},
    {"title": "Frankenstein", "year": 1818},
    {"title": "Dracula", "year": 1897},
]


def BookRow(book: Book) -> tr:
    return tr(td(book["title"]), td(book["year"]))


def Field(name: str, type: Literal["text", "number"] = "text") -> label:
    return label(name.capitalize(), input(name=name, type=type, required=True))


@app.get("/")
def index() -> HtmlPage:
    return HtmlPage(
        Head(title="Books"),
        Body(
            h1("Books"),
            table(
                thead(tr(th("Title"), th("Year"))),
                tbody(map(BookRow, books), id="books"),
            ),
            form(
                Field("title"),
                Field("year", type="number"),
                button("Add"),
                hx_post="/books",
                hx_target="#books",
                hx_swap="beforeend",
            ),
            htmx_version="2.0.11",
        ),
        lang="en",
    )


@app.post("/books")
def add_book(data: Parser[Book]) -> tr:
    book = data.validate()
    books.append(book)
    return BookRow(book)


if __name__ == "__main__":
    uvicorn.run(app)
```

Run it with [uv](https://docs.astral.sh/uv/), which installs the dependencies, and Python 3.14 if you do not have it:

```
uv run app.py
```

Open http://127.0.0.1:8000 and add a book. htmx sends the form and puts the returned row at the end of the table. `BookRow` renders the rows of the page and also the new one. The class `Book` gives a row its types and turns the text from the field Year into an `int`.

Now rename `hx_swap` to `hx_swp` and check the file:

```
uvx --python 3.14 --with "ludic[full]" mypy app.py
# app.py:48: error: Unexpected keyword argument "hx_swp" for "form"; did you mean "hx_swap"?
```

---

*"I've just composed my first `PageLayout` component and I have no words!"*

– Igor Davydenko

---

## Installation

```
pip install ludic           # renders HTML, has a single dependency
pip install "ludic[full]"   # adds Starlette, uvicorn, form parsing and code highlighting
```

Ludic 1.x requires Python 3.14+. On Python 3.12 and 3.13, pip installs Ludic 0.5.x, which uses f-strings instead of t-strings. To start from a project template, follow the [Getting Started guide](https://getludic.dev/docs/getting-started).

For type checking, use mypy 2.0 or newer with the plugin. Without it, mypy checks HTML elements but not the attributes of your own components:

```toml
[tool.mypy]
plugins = ["ludic.mypy_plugin"]
```

pyright and ty work without configuration but report less. See [what each type checker reports](https://getludic.dev/docs/#type-checking).

## Checks During Development

Some mistakes are not type errors, but the page is wrong. During development, Ludic warns about them, for example about a field without a label, an element in an f-string or a typo in code that you do not check with mypy:

```
app.py:12: UnknownAttributeWarning: button got an unknown attribute 'hx_pst'. Did you mean 'hx_post'?
```

`LudicApp(debug=True)` turns the checks on, and in pytest they are on by default. In FastAPI, Django and other apps, start Python with `python -X dev`. In production they are off and take no time. See [all the warnings](https://getludic.dev/docs/checks).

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

- **[htmx](https://getludic.dev/docs/htmx)**: typed `hx_*` attributes and response headers. The [examples](https://getludic.dev/examples/) show patterns such as click to edit and infinite scroll.
- **[Strict components](https://getludic.dev/docs/components#strict-components)**: declare the exact types and order of the children.
- **[Escaping](https://getludic.dev/docs/components#using-t-strings)**: text is escaped by default. Mark trusted markup with `Safe` from `ludic.types`.
- **[Handlers](https://getludic.dev/docs/web-framework)**: return an element, a t-string or a list, also with a status: `return li("Pen"), 201`.
- **Addresses of handlers**: `request.url_path_for(detail, id=7)` gives the address of the function `detail`.
- **[Styles](https://getludic.dev/docs/styles) and [themes](https://getludic.dev/docs/themes)**: components can have their own CSS and read colors, fonts and sizes from a theme.
- **[Catalog](https://getludic.dev/catalog/)**: ready-made forms, tables, navigation, typography and responsive layouts based on the book [Every Layout](https://every-layout.dev/).
- **[Web components](https://getludic.dev/docs/components#custom-html-elements)**: describe a custom element with a typed class, or [generate the classes](https://getludic.dev/docs/components#generating-classes-from-a-manifest) from a manifest (experimental).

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

The HTML is the same, but its constant parts are written only once. Measured with [our benchmarks](https://github.com/getludic/ludic/tree/main/benchmarks) on one computer, in µs:

| | Ludic | With `compiled` | Jinja2 |
|---|--:|--:|--:|
| Table with 1,000 rows | 6,042 | 1,143 | 1,897 |
| 20 cards written with elements | 214 | 54 | 63 |
| 50 paragraphs written as t-strings | 181 | 112 | 121 |
| Page with a form | 57 | 33 | 25 |
| 20 cards made of catalog components | 408 | 407 | 63 |

Components do not get faster. See [when it helps and how we measured](https://getludic.dev/docs/performance).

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

## Upgrading From 0.5

Ludic 1.0 replaced f-strings and `FormatContext` with t-strings. Change `f"` to `t"` wherever a string contains an element, because an f-string shows its tags as text:

```python
div(f"Hello {b('World')}")  # 0.5
div(t"Hello {b('World')}")  # 1.x
```

## Coding Agents

The repository contains [skills for coding agents](https://github.com/getludic/ludic/blob/main/skills/README.md) that describe how to write Ludic components and web apps. The documentation is also available as [llms.txt](https://getludic.dev/llms.txt).

## Contributing

Contributions are welcome, see the [contribution guide](https://github.com/getludic/ludic/blob/main/CONTRIBUTING.md). Report bugs in [Issues](https://github.com/getludic/ludic/issues), and suggest features in [Discussions](https://github.com/getludic/ludic/discussions). Ask and share ideas on [Discord](https://discord.gg/7nK4zAXAYC), and follow the news on [Bluesky](https://bsky.app/profile/getludic.bsky.social).
