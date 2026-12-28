---
name: ludic
description: >-
  Write HTML pages, typed components and htmx web apps in Python with Ludic. Use
  this skill whenever code imports ludic or a project depends on it: pages,
  components, forms, tables, layouts, themes, t-strings, handlers and Endpoint
  classes for LudicApp, FastAPI or Django, fragments for htmx, URLs, web
  components, and reports of type checkers about Ludic code. Also use it when
  Python code builds HTML with t-strings (PEP 750) and the project has no other
  library for it.
metadata:
  version: "1.6"
---

# Ludic

Ludic builds HTML from Python: `p("Hello", id="x")`. This describes version 1.6 and newer. If the lock file has an older one, also read [old-versions.md](references/old-versions.md).

## An application

`pip install "ludic[full]"` installs what it needs, also for forms. Run it with `uvicorn app:app`.

```python
from collections.abc import Mapping
from typing import Annotated

from ludic import Attrs
from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.forms import FieldMeta, Form, create_fields
from ludic.catalog.headers import H1
from ludic.catalog.layouts import Center, Stack
from ludic.catalog.lists import List
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.typography import Link
from ludic.html import b, main, p
from ludic.types import AnyChildren
from ludic.web import LudicApp, Request
from ludic.web.datastructures import FormData
from ludic.web.parsers import Parser, ValidationError

app = LudicApp()


def not_empty(text: str) -> str:
    if not text.strip():
        raise ValidationError("Fill in this field.")
    return text.strip()


class Book(Attrs):
    title: Annotated[str, FieldMeta(parser=not_empty)]
    year: Annotated[int, FieldMeta(type="number")]


BOOKS: dict[int, Book] = {1: {"title": "Emma", "year": 1815}}


def page(title: str, *children: AnyChildren) -> HtmlPage:
    content = main(Center(Stack(H1(title), *children)))
    return HtmlPage(Head(title=title), Body(content, htmx_version="2.0.11"), lang="en")


def book_form(
    request: Request,
    data: FormData | None = None,
    errors: Mapping[str, str] | None = None,
) -> Form:
    return Form(
        *create_fields(data, spec=Book, errors=errors),
        ButtonPrimary("Add"),
        hx_post=request.url_path_for(add_book),
    )


@app.get("/books")
def book_list(request: Request) -> List:
    return List(
        (
            Link(book["title"], to=request.url_path_for(show_book, id=id))
            for id, book in BOOKS.items()
        ),
        hx_get=request.url_path_for(book_list),
        hx_trigger="book-added from:body",
    )


@app.get("/")
def index(request: Request) -> HtmlPage:
    return page("Books", book_list(request), book_form(request))


@app.get("/books/{id:int}")
def show_book(id: int) -> HtmlPage | tuple[HtmlPage, int]:
    if not (book := BOOKS.get(id)):
        return page("Not found", "There is no such book."), 404
    return page("Book", p(t"{b(book['title'])} is from {book['year']}."))


@app.post("/books")
def add_book(
    request: Request, data: Parser[Book]
) -> Form | tuple[Form, int, dict[str, str]]:
    try:
        book = data.validate()
    except ValidationError as error:
        return book_form(request, data.form_data, error.errors)
    BOOKS[len(BOOKS) + 1] = book
    return book_form(request), 201, {"HX-Trigger": "book-added"}
```

- The browser gets a whole page, htmx only the part that changes. With `Head`, it replaces the whole target (`outerHTML`).
- Return a form with errors without an error status, htmx 2 ignores the content of 4xx and 5xx.

## Elements

`ludic.html` has every HTML element under its own name, only `del` is `del_`. Do not look them up.

```python
from ludic.html import a, b, div, input, li, p, ul

name, items = "Ann", ["One", "Two"]

p(t"Hello {b(name)}, it costs {1234.5:,.2f}.")
# → <p>Hello <b>Ann</b>, it costs 1,234.50.</p>

div(ul(li(item) for item in items), None if items else p("Nothing here."))
# → <div><ul><li>One</li><li>Two</li></ul></div>

a("Home", href=t"/{name}", class_="link", title=None)
# → <a href="/Ann" class="link">Home</a>

input(name="agree", type="checkbox", checked=True, aria_describedby="terms")
# → <input name="agree" type="checkbox" checked="checked" aria-describedby="terms">
```

- **Text with elements inside** is a t-string or separate children, both are good. An f-string shows the tags as text.
- **Texts are always escaped.** `Safe("<b>trusted</b>")` from `ludic.types` is not, so put there nothing from users.
- **`None` leaves out** an attribute or a child, also for type checkers. Your own components accept it only where you declare it.
- **All attributes** of HTML, htmx and ARIA work, with `_` instead of `-`: `hx_get`, `aria_label`, `data_id`. `tabindex` and others without a dash are as in HTML. Words of Python are `class_`, `for_`. Other names go to `attrs={"@click": "open"}`.
- `classes=["a", "b"]`, `style={"color": "red"}`, `hx_vals={"id": 7}`.

| Value | HTML |
|---|---|
| `checked=True` | `checked="checked"` |
| `aria_hidden=True`, `hx_boost=True` | `"true"` |
| `False` | left out, but `"false"` in `hx_boost`, `hx_push_url`, `draggable`, `spellcheck`, `contenteditable`, `aria_expanded`, `aria_pressed`, `aria_checked`, `aria_selected` |
| `maxlength=0` | `"0"` |
| `value=""` | left out, but `img(alt="")` and `option(value="")` stay |

To be sure, print it: `python -c 'from ludic.html import a; print(a(hidden=True).to_html())'`.

## The catalog

Use `ludic.catalog` before raw `div`, `form` or `table`, which have hardly any styles:

- `pages`: `HtmlPage`, `Head`, `Body`. `Head` writes the title, the charset, the viewport for phones, the styles, and a `meta` named `htmx-config`. Its children are more elements for the head. There is no script without `htmx_version` (`htmx_path`, `htmx_enabled`) of `Body` or `dark_theme` of `Head`. `ColorSchemeToggle` is for the dark mode.
- `layouts`: `Stack` (a column with spaces), `Cluster` (a row that wraps), `Grid` (responsive columns), `Switcher` (columns, or rows if there is no space), `WithSidebar(Sidebar(...), content)`, `Center` (limits the width), `Box` (padding and a background), `Cover` (as high as the window), `Frame`.
- `forms`: `Form`, `InputField`, `TextAreaField("text", label="Note", name="note")`, `SelectField(Option("Red", value="r", selected=True), label="Color", name="color")`, `ChoiceField(choices=[("r", "Red")], selected="r", name="color")` for radio buttons, `create_fields`.
- `tables`: `Table(TableHead("Name", "Age"), TableRow("Ann", 42, id="ann"))`. `None` is an empty cell.
- `buttons`: `Button`, `ButtonPrimary`, `ButtonSecondary`, `ButtonSuccess`, `ButtonInfo`, `ButtonWarning`, `ButtonDanger`, `ButtonLink("Edit", to="/edit")`.
- `typography`: `Paragraph`, `Link("Home", to="/")`, `Code`, `CodeBlock("x = 1", language="python")`. `headers`: `H1` to `H4`.
- `navigation`: `Navigation(NavItem("Home", to="/", active=True))`, `NavBar` for a bar at the top, `TableOfContents`.
- `messages`: `Message(Title("Saved"), "All is well.")`, `MessageSuccess`, `MessageInfo`, `MessageWarning`, `MessageDanger`.
- `cards`: `Card`, with `to="/url"` a link. `tabs`: `Tabs(Tab("Text", label="First"))`.
- `lists`: `List("One", "Two")`, `NumberedList`. `items`: `Pairs(items=[("Name", "Ann")])`.
- `loaders`: `LazyLoader(load_url="/report")` gets its content after the page. `quotes`: `Quote`. `icons`: `WithIcon(Icon(src="/i.svg", alt=""), "Text")`.

They take the attributes of their HTML element too. Those of a field go to the `input`, and `error="..."` shows a message:

```python
from ludic.catalog.forms import InputField

InputField(label="Name", name="name", id="x", required=True)
# → <div class="form-field"><label for="x">Name</label><input name="name" id="x" required="required"></div>
```

## Your own component

A function is often enough, such as `page` above. A class has styles, and its children and attributes are checked:

```python
from typing import NotRequired

from ludic import Attrs, Component
from ludic.html import article, h2, p, style
from ludic.types import AnyChildren


class NoteAttrs(Attrs):
    heading: NotRequired[str | None]


class Note(Component[AnyChildren, NoteAttrs]):
    classes = ["note"]
    styles = style.use(
        lambda theme: {
            ".note": {"padding": theme.sizes.m, "color": theme.colors.primary},
        }
    )

    def render(self) -> article:
        heading = self.attrs.get("heading")
        return article(h2(heading) if heading else None, *self.children)


Note(p("Water them."), heading="Plants")
# → <article class="note"><h2>Plants</h2><p>Water them.</p></article>
```

- `ComponentStrict[A, B, Attrs]` takes exactly these children. `NoChildren` from `ludic.types` allows none, `NoAttrs` no attributes.
- `render()` returns one element, or `Blank(...)` from `ludic` with more of them or a text.
- `classes` are added to this element. `styles` are in every `HtmlPage`.
- To accept `id`, `class_`, `hx_*` and others, inherit from `GlobalAttrs` instead of `Attrs` and pass them on: `article(..., **self.attrs_for(article))`.

## Handlers

`LudicApp` is a Starlette application with `@app.get`, `post`, `put`, `patch` and `delete`. All imports for handlers, `async` or not:

```python
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.datastructures import FormData, Headers, QueryParams
from ludic.web.exceptions import NotFoundError
from ludic.web.parsers import ListParser, Parser, ValidationError
from starlette.responses import RedirectResponse
```

| Parameter | Value |
|---|---|
| `id: int` for `/books/{id:int}` | from the path. Take all of its parameters or none |
| `page: str \| None = None` | `?page=2`, as a text |
| `params: QueryParams` | the whole query, `params.get("tag")`, `params.getlist("tag")` |
| `request: Request`, `headers: Headers` | as in Starlette |
| `data: Parser[Book]` | a form, checked and converted |
| `form: FormData` | a form as it was sent: `form.get("name", "")`, `form.getlist("name")`. Enough for a few texts that need no check |

| Return value | Response |
|---|---|
| an element, a list or a generator of them, a t-string, `Safe` | HTML, status 200 |
| `element, 404` or `element, {"HX-Trigger": "saved"}` or `element, 201, {...}` | HTML with a status, headers or both, also for a whole page |
| `None` | 204, htmx changes nothing. For `DELETE` from htmx, the same as `[]` |
| `[]` | nothing replaces the target, so it is removed |
| `RedirectResponse(url, 303)` or another response of Starlette | sent as it is |

The return type can be a union, such as `Form | RedirectResponse`. `raise NotFoundError("No such book")` answers with a plain text, or with the page from a handler with `@app.exception_handler(404)`. There are also `BadRequestError`, `UnauthorizedError`, `ForbiddenError`, `TooManyRequestsError`, and `ClientError("Taken", status_code=409)`.

## Links

`request.url_path_for(show_book, id=1)` gets the handler itself. Unlike a text, the address stays right if the path changes or the app is mounted, and its parameters are quoted. Add a query after it, with `urllib.parse.urlencode` for values from users. A name is only for what has no function: `request.url_path_for("static", path="style.css")`.

Do not use `request.url_for(...)` for links. Its host comes from the client and can be a foreign one.

## Check your work

1. **mypy 2.0 or newer with `plugins = ["ludic.mypy_plugin"]`** in `[tool.mypy]`. Only the plugin checks the attributes of your own components.
2. **Tests** with `TestClient(app)` from `starlette.testclient`. Read the warnings of Ludic at the end of the output of pytest. Elsewhere, `LudicApp(debug=True)` turns them on.

## Open only when you need it

In the folder `references`:

| File | Open it when |
|---|---|
| `forms.md` | a form has a select, checkboxes or files, edits a record, or needs other checks |
| `editable-tables.md` | one form edits many rows |
| `endpoints.md` | you write an `Endpoint` class |
| `fastapi.md` | the project uses FastAPI |
| `django.md` | the project uses Django, or templates of Jinja2 |
| `themes.md` | you change colors, fonts, sizes, or add a dark mode |
| `layout-classes.md` | spacing, alignment or borders are not what you want |
| `linked-styles.md` | the styles should not be in every page, or a login blocks them |
| `absolute-urls.md` | you need URLs with a domain, or deploy behind a proxy |
| `untrusted-html.md` | users write HTML, addresses of links or values for JavaScript, not only texts |
| `htmx-4.md` | the page uses htmx 4 |
| `custom-elements.md` | you use web components |
| `type-checkers.md` | a type checker reports correct code, or it is not mypy |
| `compiled.md` | a page with hundreds of rows is slow |
| `old-versions.md` | the project has Ludic 1.5 or older |

In the source, open the file, such as `ludic/catalog/forms.py`. Search tools that respect `.gitignore` find nothing in a virtual environment.
