<p align="center">
    <img width="300" src="https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/ludic.png" alt="Ludic Logo">
</p>

[![PyPI](https://img.shields.io/pypi/v/ludic)](https://pypi.org/project/ludic/) [![Python 3.14+](https://img.shields.io/badge/Python-3.14+-blue)](https://www.python.org/downloads/) [![test](https://github.com/getludic/ludic/actions/workflows/test.yaml/badge.svg)](https://github.com/getludic/ludic/actions) [![codecov](https://codecov.io/gh/getludic/ludic/graph/badge.svg?token=BBDNJWHMGX)](https://codecov.io/gh/getludic/ludic) [![Discord Server](https://img.shields.io/badge/discord-ludic-black)](https://discord.gg/7nK4zAXAYC)

**Type-safe HTML components for humans and agents.** Write whole pages in plain Python, with little code and no CSS of your own. The type checker finds many mistakes before a page renders, yours and those of your coding agent. Use Ludic with FastAPI, Starlette, Django or any other framework, and with [htmx](https://htmx.org/) when a page needs to be interactive.

**[Documentation](https://getludic.dev/docs/)** · **[Examples](https://getludic.dev/examples/)** · **[Catalog of components](https://getludic.dev/catalog/)** · **[Designs](https://getludic.dev/looks/)**

<img width="1040" src="https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/boats.png" alt="The page in a browser: the heading Ida's boats on a blue background with a pattern of waves, a form with the question How long?, and three cards with the prices of a rowing boat, a canoe and a raft with a grill">

This is the whole application. There is no template, and you write no CSS and no JavaScript:

```python
"""The boats of Ida, a whole application in one file."""

from ludic import catalog as c
from ludic.html import button, footer, h1, main, p, section
from ludic.styles.themes import Colors, LightTheme, set_default_theme
from ludic.web import LudicApp, Request

app = LudicApp()
set_default_theme(LightTheme(look="poster", colors=Colors(primary="#0b5c80")))

BOATS = {"Rowing boat": 9, "Canoe": 12, "Raft with a grill": 40}
TIMES = {"1": "One hour", "2": "Two hours", "4": "Half a day"}


@app.get("/")
def index(request: Request, hours: int = 1) -> c.HtmlPage:
    field = c.Fields(request.query_params)
    form = c.Form(
        field("hours", label="How long?", type="radio", options=TIMES, value=1),
        button("Show the prices"),
        method="get",
        refresh=["boats"],
    )
    boats = [
        c.Card(c.Stat(f"€{price * hours}", label=name)) for name, price in BOATS.items()
    ]
    return c.HtmlPage(
        main(
            c.Hero(
                h1("Ida's boats"),
                p("On the lake in five minutes."),
                side=c.Card(form),
            ),
            section(c.Switcher(boats, id="boats")),
        ),
        footer(p("The red hut at the north pier, open from 9 to 20")),
        title="Ida's boats",
        lang="en",
        htmx_version="2.0.11",
    )
```

Run it with [uv](https://docs.astral.sh/uv/), which installs the dependencies, and Python if you do not have it. [The file](https://github.com/getludic/ludic/blob/main/examples/boats.py) has only a few lines more, for uv and to start the server:

```
uv run https://raw.githubusercontent.com/getludic/ludic/main/examples/boats.py
```

Then open http://127.0.0.1:8000 and choose two hours. The prices change without a new page.

## Six Designs

One word gives all pages a finished design, and its colors are made from the one that you choose:

```python
set_default_theme(LightTheme(look="newspaper", colors=Colors(primary="#1769aa")))
```

[![Six websites, each in another design: a bakery in label, beekeepers in poster, a solar company in newspaper, a climbing hall in pebble, a workshop for bicycles in blueprint and caretakers in board](https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/looks.jpg)](https://getludic.dev/looks/)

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

The `t"..."` is a [template string](https://docs.python.org/3.14/library/string.templatelib.html), new in Python 3.14. Elements in it stay elements and any other value is escaped. See [how to write HTML with t-strings](https://getludic.dev/docs/t-strings).

Many mistakes in the markup are type errors. This is what [mypy](https://mypy-lang.org/) reports with the Ludic plugin:

```python
button("Save", type="sumbit")
# error: Argument "type" to "button" has incompatible type "Literal['sumbit']";
#        expected "Literal['submit', 'reset', 'button'] | None"

Link("here", too="/home")
# error: Unexpected keyword argument "too" for "Link"; did you mean "to"?
```

Some other mistakes, such as a field without a label, are [warnings during development](https://getludic.dev/docs/checks).

## Installation

```
pip install ludic           # renders HTML, has a single dependency
pip install "ludic[full]"   # adds Starlette, uvicorn, form parsing and code highlighting
```

Ludic 1.x requires Python 3.14+. On Python 3.12 and 3.13, pip installs Ludic 0.5.x, which uses [f-strings instead of t-strings](https://getludic.dev/docs/t-strings). To start from a project template, follow the [Getting Started guide](https://getludic.dev/docs/getting-started).

For type checking, use mypy 2.0 or newer with the plugin. Without it, mypy checks HTML elements but not the attributes of your own components:

```toml
[tool.mypy]
plugins = ["ludic.mypy_plugin"]
```

pyright and ty work without configuration but report less. See [what each type checker reports](https://getludic.dev/docs/#type-checking).

## What Is Included

- **Your framework**: return elements in [Starlette](https://getludic.dev/docs/web-framework) and [FastAPI](https://getludic.dev/docs/integrations#fastapi), or wrap them in a response in [Django](https://getludic.dev/docs/integrations#django). Anywhere else, `element.to_html()` returns a string. In a `LudicApp`, a parameter such as `hours: int = 1` takes its value from the address.
- **[htmx](https://getludic.dev/docs/htmx)**: typed `hx_*` attributes and response headers, for htmx 2 and 4. The [examples](https://getludic.dev/examples/) show patterns such as click to edit and infinite scroll.
- **[Forms](https://getludic.dev/docs/forms)**: one class gives you the fields, checks what the user sent and shows the errors next to the fields.
- **[Catalog](https://getludic.dev/catalog/)**: the parts of a page, such as a hero, cards, tables from dictionaries and charts, and responsive layouts based on the book [Every Layout](https://every-layout.dev/). Plain HTML elements look finished too.
- **[Styles](https://getludic.dev/docs/styles) and [themes](https://getludic.dev/docs/themes)**: choose one of the [six designs](https://getludic.dev/looks/) and change what you like. Components can have their own CSS and read colors, fonts and sizes from the theme. Classes of Tailwind CSS 4 work too.
- **SVG**: typed elements for icons and drawings in `ludic.svg`.
- **[Web components](https://getludic.dev/docs/components#custom-html-elements)**: describe a custom element with a typed class.
- **[Safe values](https://getludic.dev/docs/security)**: a value from a user in a t-string stays a value, also in a script, in CSS and in the address of a link.
- **[Compiled functions](https://getludic.dev/docs/performance)**: a decorator for functions that render many times, such as the row of a long table.
- **Coding agents**: a [skill](https://github.com/getludic/ludic/blob/main/skills/README.md) that teaches them to write Ludic, and the documentation as [llms.txt](https://getludic.dev/llms.txt).

[Compare Ludic](https://getludic.dev/docs/comparison) with Jinja2, Django templates, htpy, FastHTML and tdom, and see when they are a better fit.

> *"I've just composed my first `PageLayout` component and I have no words!"* – Igor Davydenko

## Contributing

Contributions are welcome, see the [contribution guide](https://github.com/getludic/ludic/blob/main/CONTRIBUTING.md). Report bugs in [Issues](https://github.com/getludic/ludic/issues) and suggest features in [Discussions](https://github.com/getludic/ludic/discussions). Ask and share ideas on [Discord](https://discord.gg/7nK4zAXAYC), and follow the news on [Bluesky](https://bsky.app/profile/getludic.bsky.social).

**How Ludic is developed:** since December 2026, an AI agent (Claude) writes and merges most of the changes. The author decides on the direction, large features and breaking changes. Every change is a pull request that has to pass the tests and type checks, and commits written with AI say so.
