<p align="center">
    <img width="300" src="https://raw.githubusercontent.com/getludic/ludic/main/docs/assets/ludic.png" alt="Ludic Logo">
</p>

[![PyPI](https://img.shields.io/pypi/v/ludic)](https://pypi.org/project/ludic/) [![Python 3.14+](https://img.shields.io/badge/Python-3.14+-blue)](https://www.python.org/downloads/) [![test](https://github.com/getludic/ludic/actions/workflows/test.yaml/badge.svg)](https://github.com/getludic/ludic/actions) [![codecov](https://codecov.io/gh/getludic/ludic/graph/badge.svg?token=BBDNJWHMGX)](https://codecov.io/gh/getludic/ludic) [![Discord Server](https://img.shields.io/badge/discord-ludic-black)](https://discord.gg/7nK4zAXAYC)

Ludic lets you write HTML as typed Python components. Your type checker finds unknown attributes, missing arguments and wrong children before a page ever renders. Use it with FastAPI, Starlette, Django or any other framework, and with [htmx](https://htmx.org/) when a page needs to be interactive.

**[Documentation](https://getludic.dev/docs/)** · **[Examples](https://getludic.dev/examples/)** · **[Catalog of components](https://getludic.dev/catalog/)**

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
#        expected "Literal['submit', 'reset', 'button']"

div("Test", href="/home")
# error: Unexpected keyword argument "href" for "div"

Link("here", too="/home")
# error: Unexpected keyword argument "too" for "Link"; did you mean "to"?
```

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

Open http://127.0.0.1:8000 and click the button. htmx replaces it with the HTML from `/counter/<n>`. The page and the response use the same component.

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

- **Your framework**: return elements in [Starlette](https://getludic.dev/docs/web-framework) and [FastAPI](https://getludic.dev/docs/integrations#fastapi), or wrap them in a response in [Django](https://getludic.dev/docs/integrations#django). Anywhere else, `element.to_html()` returns a string.
- **[htmx](https://getludic.dev/docs/htmx)**: typed `hx_*` attributes and response headers. The [examples](https://getludic.dev/examples/) show patterns such as click to edit and infinite scroll.
- **[Catalog](https://getludic.dev/catalog/)**: ready-made forms, tables, navigation, typography and responsive layouts based on the book [Every Layout](https://every-layout.dev/).
- **[Styles](https://getludic.dev/docs/styles) and [themes](https://getludic.dev/docs/themes)**: components can have their own CSS and read colors, fonts and sizes from a theme.
- **[Web components](https://getludic.dev/docs/components#custom-html-elements)**: describe a custom element with a typed class.
- **[Safe values](https://getludic.dev/docs/security)**: a value from a user in a t-string stays a value, also in a script, in CSS and in the address of a link.
- **[Compiled functions](https://getludic.dev/docs/performance)**: a decorator for functions that render many times, such as the row of a long table.
- **Coding agents**: [skills](https://github.com/getludic/ludic/blob/main/skills/README.md) that teach them to write Ludic, and the documentation as [llms.txt](https://getludic.dev/llms.txt).

[Compare Ludic](https://getludic.dev/docs/comparison) with Jinja2, Django templates, htpy, FastHTML and tdom, and see when they are a better fit.

---

*"I've just composed my first `PageLayout` component and I have no words!"* – Igor Davydenko

---

## Contributing

Contributions are welcome, see the [contribution guide](https://github.com/getludic/ludic/blob/main/CONTRIBUTING.md). Report bugs in [Issues](https://github.com/getludic/ludic/issues) and suggest features in [Discussions](https://github.com/getludic/ludic/discussions). Ask and share ideas on [Discord](https://discord.gg/7nK4zAXAYC), and follow the news on [Bluesky](https://bsky.app/profile/getludic.bsky.social).
