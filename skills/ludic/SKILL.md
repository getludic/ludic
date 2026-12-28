---
name: ludic
description: >-
  Write HTML pages, typed components and htmx web apps in Python with Ludic. Use
  this skill whenever code imports ludic or a project depends on it: building or
  changing a page, a component, a form, a table or a layout, styling it with a
  theme or dark mode, mixing elements with text in t-strings, writing handlers
  and Endpoint classes for LudicApp, FastAPI or Django, reading forms with
  Parser, returning fragments to htmx, making links and URLs from a request,
  marking trusted HTML with Safe, using web components, and fixing what mypy or
  another type checker reports about Ludic code. Also use it when Python code
  builds HTML with t-strings (PEP 750) and the project has no other library for
  it.
metadata:
  type: framework-guide
  framework: ludic
  version: "1.6"
---

# Ludic

Ludic builds HTML from Python classes: `p("Hello", id="x")`. Children are positional arguments, attributes are keyword arguments, and type checkers know both.

**Check the version first**, in the lock file or with `python -c "from importlib.metadata import version; print(version('ludic'))"`. This skill describes Ludic 1.6 and newer. If the project has 1.5 or older, also read [old-versions.md](references/old-versions.md), because some code below renders wrong there.

## What exists

Use these components before you write raw `div`, `form`, `input` or `table`. They bring their own styles, raw elements have hardly any. All are in `ludic.catalog`:

- `pages`: `HtmlPage(Head(title="Books"), Body(...), lang="en")` is a whole document with the doctype and the styles. `Body(..., htmx_version="2.0.4")` loads htmx. `ColorSchemeToggle` switches to the dark mode.
- `layouts`: `Stack` (a column with spaces), `Cluster` (a row that wraps), `Grid` (responsive columns), `Switcher` (columns, or rows if there is no space), `WithSidebar(Sidebar(...), content)`, `Center` (limits the width, in the middle of the page), `Box` (padding and a background), `Cover` (as high as the window), `Frame` (crops an image to a ratio).
- `forms`: `Form`, `InputField(label="Name", name="name")`, `TextAreaField`, `SelectField(Option("Red", value="r"), label="Color", name="color")`, `ChoiceField(choices=[("r", "Red")], name="color")` for radio buttons. `create_fields` makes the fields from a `TypedDict` with `FieldMeta`.
- `tables`: `Table(TableHead("Name", "Age"), TableRow("Ann", 42))`. `create_rows` makes the rows from a `TypedDict` with `ColumnMeta`.
- `buttons`: `Button`, `ButtonPrimary`, `ButtonSecondary`, `ButtonSuccess`, `ButtonInfo`, `ButtonWarning`, `ButtonDanger`, and `ButtonLink("Edit", to="/edit")`, a link that looks like a button.
- `typography`: `Paragraph`, `Link("Home", to="/")`, `Code`, `CodeBlock("x = 1", language="python")`.
- `headers`: `H1` to `H4`. `anchor=True` adds a link to the heading.
- `navigation`: `Navigation(NavItem("Home", to="/", active=True))` for a menu, `NavBar` for a bar at the top, `TableOfContents`.
- `messages`: `Message(Title("Saved"), "All is well.")`, `MessageSuccess`, `MessageInfo`, `MessageWarning`, `MessageDanger`.
- `cards`: `Card`, a framed box. `to="/url"` makes all of it a link.
- `tabs`: `Tabs(Tab("Text", label="First"))`, without JavaScript.
- `lists`: `List("One", "Two")` and `NumberedList` put each child into `li`, and keep an `li(..., id="x")` of yours.
- `items`: `Pairs(items=[("Name", "Ann")])` for names with values, also from `Key` and `Value`.
- `loaders`: `LazyLoader(load_url="/report")` gets its content after the page is loaded. `Loading` is an animation.
- `quotes`: `Quote`. `icons`: `Icon(src="/i.svg", alt="")` and `WithIcon(Icon(...), "Text")`.

`ludic.html` has every HTML element: `from ludic.html import div, p, main`.

## A small application

```python
from typing import override

from ludic import Attrs, Component
from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.forms import Form, InputField
from ludic.catalog.headers import H1
from ludic.catalog.layouts import Center, Stack
from ludic.catalog.lists import List
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.html import b, li, main
from ludic.types import AnyChildren
from ludic.web import LudicApp, Request
from ludic.web.parsers import Parser

app = LudicApp()


class BookForm(Attrs):
    title: str
    author: str


BOOKS: list[BookForm] = [{"title": "Emma", "author": "Jane Austen"}]


class PageAttrs(Attrs):
    title: str


class Page(Component[AnyChildren, PageAttrs]):
    """The layout that all pages share."""

    @override
    def render(self) -> HtmlPage:
        title = self.attrs["title"]
        return HtmlPage(
            Head(title=title),
            Body(main(Center(Stack(H1(title), *self.children))), htmx_version="2.0.4"),
            lang="en",
        )


def BookItem(book: BookForm) -> li:
    return li(t"{b(book['title'])} by {book['author']}")


@app.get("/")
async def index(request: Request) -> Page:
    return Page(
        List([BookItem(book) for book in BOOKS], id="books"),
        Form(
            InputField(label="Title", name="title", required=True),
            InputField(label="Author", name="author", required=True),
            ButtonPrimary("Add", type="submit"),
            hx_post=request.url_path_for("add_book"),
            hx_target="#books",
            hx_swap="beforeend",
        ),
        title="Books",
    )


@app.post("/books")
async def add_book(data: Parser[BookForm]) -> tuple[li, int]:
    book = data.validate()
    BOOKS.append(book)
    return BookItem(book), 201
```

- `pip install "ludic[full]"` installs what this needs. Run it with `uvicorn app:app --reload`.
- A handler for the browser returns a whole page. A handler for htmx returns only the fragment that changes.
- **Write `hx_swap`.** Without it, `Head` sets `outerHTML`, so the response replaces the target itself and not only its content.

## Text and elements

Text with elements inside is a t-string, `t"..."`, never an f-string. An f-string shows the tags as text.

```python
from ludic.html import a, b, li, p, ul
from ludic.types import Safe

p(t"Hello {b('World')}, it costs {1234.5:,.2f}.")
# → <p>Hello <b>World</b>, it costs 1,234.50.</p>

ul(li(name) for name in ["Ann", "Bob"])
# → <ul><li>Ann</li><li>Bob</li></ul>

a("Profile", href=t"/people/{7}", class_="link", hx_boost=True)
# → <a href="/people/7" class="link" hx-boost="true">Profile</a>

p("<b>escaped</b>", Safe("<b>trusted</b>"))
# → <p>&lt;b&gt;escaped&lt;/b&gt;<b>trusted</b></p>
```

- Everything is escaped. `Safe` turns that off, so **never put input of users into `Safe`**, also not as a part of its text. For code in `script`, use `JavaScript` from `ludic.types` with the same care.
- A list, a tuple, a generator or another iterator renders its items, and `None` renders nothing. Type checkers report `None`, so write `[p(error)] if error else []`.
- Attributes: `class_` and `for_` have an underscore at the end, others have `_` instead of `-`, such as `aria_label` or `hx_get`. `None` and `False` leave an attribute out. Names that are not valid in Python go to `attrs={"@click": "open"}`.
- `classes=["a", "b"]` is a list, `style={"color": "red"}` and `hx_vals={"id": 7}` are dictionaries.
- `element.to_html()` returns the HTML as a string.

## Your own component

A function that returns an element is enough for a small part, such as `BookItem` above. Write a class if it has styles, children or attributes to check:

```python
from typing import NotRequired, override

from ludic import Attrs, Component
from ludic.html import article, h2, p, small, style
from ludic.types import AnyChildren


class NoteAttrs(Attrs):
    heading: str
    author: NotRequired[str]


class Note(Component[AnyChildren, NoteAttrs]):
    classes = ["note"]
    styles = style.use(
        lambda theme: {
            ".note": {
                "padding": theme.sizes.m,
                "border-left": f"4px solid {theme.colors.primary}",
            }
        }
    )

    @override
    def render(self) -> article:
        author = self.attrs.get("author")
        return article(
            h2(self.attrs["heading"]),
            *self.children,
            small(t"by {author}") if author else "",
        )


Note(p("Water them."), heading="Plants", author="Ann")
# → <article class="note"><h2>Plants</h2><p>Water them.</p><small>by Ann</small></article>
```

- `Component[Child, Attrs]` takes any number of children of one type, `ComponentStrict[First, Second, Attrs]` exactly these. `NoChildren` from `ludic.types` allows none, `NoAttrs` no attributes.
- `render()` returns one element. To return more of them, or only text, return `Blank(...)` from `ludic`.
- `classes` are added to the element from `render()`. `styles` of all imported components are in every `HtmlPage`, so nothing has to be linked. Take colors and sizes from the theme there.
- Only what `render()` uses is in the page. To accept `id`, `class_`, `hx_*` and others, inherit the attributes from `GlobalAttrs` and pass them on: `div(*self.children, **self.attrs_for(div))`.
- To change only the look of a catalog component, inherit from it and set `classes` (with those of the parent) and `styles`.

## Handlers

`LudicApp` is a Starlette application, so sessions, static files, middleware and `lifespan` work as described there. Its decorators are `@app.get`, `post`, `put`, `patch` and `delete`. The name of the function is the name of the route.

A handler gets its arguments by their name and type:

| Parameter | Value |
|---|---|
| `id: str` for the path `/items/{id}` | the part of the path. It is a text, `/items/{id:int}` makes it a number. Take all parameters of the path or none |
| `page: str \| None = None` | `?page=2` from the query, always a text. Only the type `str \| None` works, so convert it in the handler |
| `data: Parser[BookForm]` | the form. `data.validate()` returns a dictionary with the types of `BookForm`, such as `int`, `bool` or `date`, or answers with the status 400 |
| `request: Request` | the request, from `ludic.web` |
| `params: QueryParams`, `headers: Headers` | the whole query and the headers, from `ludic.web.datastructures` |

| Return value | Response |
|---|---|
| `element` | HTML, status 200 |
| `element, 404` | HTML with this status |
| `element, {"HX-Trigger": "saved"}` | HTML with these headers |
| `element, 201, {"HX-Trigger": "saved"}` | HTML with both, in this order |
| `None` | empty, status 204. htmx changes nothing then |
| `RedirectResponse(url, 303)` or another response of Starlette | sent as it is |

`raise NotFoundError("No such book")` from `ludic.web.exceptions` answers with a plain text. htmx 2 ignores responses with 4xx and 5xx, see [endpoints-forms.md](references/endpoints-forms.md) to show errors of a form.

## Links

**Make URLs with `request.url_path_for("add_book")`**, with the parameters of the path as keyword arguments. Add a query as text after it, with `urllib.parse.urlencode` for values from users.

`request.url_for(...)` and `request.base_url` return absolute URLs with the host from the `Host` header. The client can send any host there, so a link, a redirect or an e-mail could lead to a foreign server. For an absolute URL, take the domain from your configuration.

## Check your work

1. **mypy with the plugin of Ludic**, version 2.0 or newer, because older ones do not know t-strings. Only the plugin checks the attributes of your own components. Fix the code, do not silence it:

   ```toml
   [tool.mypy]
   plugins = ["ludic.mypy_plugin"]
   ```

2. **The tests.** `TestClient(app)` from `starlette.testclient` calls the application. In pytest, Ludic warns about unknown attributes, wrong children and fields without a label, and says how to repair them. Read the warnings at the end of the output. Outside of pytest, `LudicApp(debug=True)` or `python -X dev` turns them on.

## Open only when you need it

| File | Open it when |
|---|---|
| [themes.md](references/themes.md) | you change colors, fonts or sizes, or add a dark mode |
| [layout-classes.md](references/layout-classes.md) | the spacing, alignment or border of a catalog component is not what you want |
| [endpoints-forms.md](references/endpoints-forms.md) | you write an `Endpoint` class, show errors of a form, or read optional values, checkboxes, files or many rows |
| [fastapi-django.md](references/fastapi-django.md) | the application is not a `LudicApp` |
| [security.md](references/security.md) | you need absolute URLs, deploy behind a proxy, or show HTML from users |
| [htmx-4.md](references/htmx-4.md) | the page uses htmx 4 or moves to it |
| [custom-elements.md](references/custom-elements.md) | you use web components |
| [type-checkers.md](references/type-checkers.md) | a type checker reports code that looks right, or the project uses ty, pyright or Pyrefly |
| [compiled.md](references/compiled.md) | a page with hundreds of rows is slow |
| [old-versions.md](references/old-versions.md) | the project has Ludic 1.5 or older |

The [examples](https://github.com/getludic/ludic/tree/main/examples) show common htmx patterns, and the source of `ludic.catalog` has an example in each docstring.
