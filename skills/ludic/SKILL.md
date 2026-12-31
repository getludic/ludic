---
name: ludic
description: >-
  Write websites, HTML pages, typed components and htmx web apps in Python with
  Ludic. Use this skill whenever code imports ludic or a project depends on it:
  pages, components, forms, tables, layouts, themes, handlers for LudicApp,
  FastAPI or Django, and reports of type checkers about Ludic code. Also use it
  when Python code builds HTML with t-strings (PEP 750) and the project has no
  other library for it.
metadata:
  version: "1.7"
---

# Ludic

Ludic builds HTML from Python: `p("Hello", id="x")`. This is for 1.7. For an older version in the lock file, read `references/old-versions.md`.

**All components with all their arguments are in `references/components.md`**, so do not read the source.

## An application

Who reads the page: a visitor, as in `index`, or somebody at work, as in `bookings`? And which `look` below fits the customer?

`pip install "ludic[full]"`, then `uvicorn app:app`:

```python
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated

from ludic import Attrs
from ludic import catalog as c
from ludic.html import a, b, button, footer, h1, h2, h3, main, p, section
from ludic.styles.themes import Colors, LightTheme, set_default_theme
from ludic.types import AnyChildren, Nested
from ludic.web import LudicApp, Request
from ludic.web.exceptions import NotFoundError
from ludic.web.parsers import Parser, ValidationError, not_empty
from starlette.responses import RedirectResponse

app = LudicApp()
# For a workshop. Choose yours below
set_default_theme(LightTheme(look="label", colors=Colors(primary="#9a3412")))


@dataclass
class Course:
    name: str
    text: str
    date: str
    price: int
    free: int


class Booking(Attrs):
    name: Annotated[str, not_empty]
    email: Annotated[str, not_empty]
    places: int


COURSES = {
    1: Course("First bowl", "Three evenings.", "12 January", 120, 8),
    2: Course("Glazes", "Fire and colors.", "19 January", 90, 0),
    3: Course("Family Sunday", "Clay for children from five.", "24 January", 45, 6),
}
BOOKINGS: list[tuple[Course, Booking]] = []


def get_course(id: int) -> Course:
    if not (course := COURSES.get(id)):
        raise NotFoundError("No such course")
    return course


def page(
    request: Request, title: str, *children: Nested[AnyChildren | None]
) -> c.HtmlPage:
    menu = c.Navigation({"Courses": "/", "Prices": "/#prices"}, current=request.url)
    top = c.NavBar(a("Clay & Fire", href="/"), menu)
    end = footer(p("Station Road 3"), p(a("For our team", href="/bookings")))
    content = main(*children)
    return c.HtmlPage(top, content, end, title=title, lang="en", htmx_version="2.0.11")


def course_card(request: Request, id: int, course: Course) -> c.Card:
    facts = c.Pairs({"Date": course.date, "Price": f"€{course.price}"})
    link = c.ButtonLink("Book a place", to=request.url_path_for(book, id=id))
    action = link if course.free else c.Badge("Full")
    return c.Card(h3(course.name), p(course.text), facts, action)


@app.get("/")
def index(request: Request) -> c.HtmlPage:
    times = c.Pairs({"Weekdays": "14:00 to 20:00", "Saturday": "9:00 to 16:00"})
    welcome = c.Hero(
        h1("Make your own bowl"),
        p("Courses in small groups."),
        c.ButtonLink("Choose a course", to="#courses", kind="primary"),
        side=c.Card(h2("Open"), times),
    )
    cards = [course_card(request, id, course) for id, course in COURSES.items()]
    courses = section(h2("Courses", id="courses"), c.Grid(cards, columns=3))
    prices = c.List(
        c.Item("A day at the wheel", note="With clay for two bowls", side="€25"),
        c.Item("Firing", note="Ready in a week", side="€8"),
    )
    studio = section(h2("Without a course", id="prices"), prices)
    needs = section(h2("What you need"), p("Old clothes."))
    parts = welcome, courses, c.Switcher(studio, needs)
    return page(request, "Pottery courses", *parts)


def book_page(
    request: Request, id: int, values: object, errors: Mapping[str, str]
) -> c.HtmlPage:
    course = get_course(id)
    field = c.Fields(values, errors, spec=Booking)
    form = c.Form(
        field("name"),
        field("email", type="email"),
        field("places", type="number", value=1),
        button("Book"),
        method="post",
    )
    facts = c.Pairs({"Date": course.date, "Price": f"€{course.price}"})
    side = c.Sidebar(c.Box(h2(course.name), facts))
    return page(request, "Book", h1("Book a place"), c.WithSidebar(form, side))


@app.get("/courses/{id:int}")
def book(request: Request, id: int) -> c.HtmlPage:
    return book_page(request, id, None, {})


@app.post("/courses/{id:int}")
def save_booking(
    request: Request, id: int, data: Parser[Booking]
) -> c.HtmlPage | RedirectResponse:
    course = get_course(id)
    try:
        booking = data.validate()
        if not 0 < booking["places"] <= course.free:
            raise ValidationError(errors={"places": "There are not so many."})
    except ValidationError as error:
        return book_page(request, id, data.form_data, error.errors)
    course.free -= booking["places"]
    BOOKINGS.append((course, booking))
    return RedirectResponse(request.url_path_for(thanks), 303)


@app.get("/thanks")
def thanks(request: Request) -> c.HtmlPage:
    return page(request, "Thank you", h1("Thank you"), p("Your place is booked."))


# In real use, this needs a sign-in
@app.get("/bookings")
def bookings(request: Request, q: str = "") -> c.HtmlPage:
    rows = [
        {"Name": x["name"], "Course": course.name, "Places": x["places"]}
        for course, x in BOOKINGS
        if q.lower() in x["name"].lower()
    ]
    field = c.Fields(request.query_params)
    search = field("q", type="search", label=None, placeholder="Name", autofocus=True)
    table = c.Table(rows, id="bookings", empty="No bookings.")
    content = main(c.Form(search, table, method="get", refresh=["bookings"]))
    top = c.NavBar(b("Bookings"), a("Website", href="/"), invert=True)
    return c.HtmlPage(
        top, content, title="Bookings", lang="en", compact=True, htmx_version="2.0.11"
    )
```

Choose a `look`:

| `look` | For |
|---|---|
| `"label"` | somebody who sells a few good things under their own name: a bakery, a restaurant, a winery, a workshop, a museum |
| `"newspaper"` | somebody who has something to say: an association, a school, a town, a cooperative, long texts, many numbers. Not for a tool that people work with the whole day |
| `"poster"` | somebody who wants to be seen: an event, a club, a campaign, a shop. Not for a tool that people work with the whole day |
| `"pebble"` | people who are not good with computers or read without glasses: a pharmacy, a doctor for children, a community. Also when nothing else fits |
| `"blueprint"` | somebody whose prices, times and numbers people look up: a repair shop, a technician. Only where something is measured, built or repaired |
| `"board"` | a tool that people work with the whole day, with `compact=True`. Not for a website |
| without | a calm page in the colors of the customer |

A look makes all colors from `primary`. What you give wins: `Colors(background=...)`, `fonts`, `styles` for CSS.

- With `refresh`, htmx takes only these ids from the whole page. For your own `hx_get`, return only the part that changes. It replaces the whole target.
- Return a form with errors with status 200: htmx 2 ignores 4xx and 5xx.

## The catalog

In `main`, write a `section` or a `c.Band` for each part of the page. `description=` is for search engines.

| You have | Write |
|---|---|
| a page for work | `c.HtmlPage(..., compact=True)`, its name in `c.NavBar(b(name), invert=True)`, not in an `h1` |
| things of the same kind: goods, people, prices | `c.Grid(cards, columns=3)` with a `c.Card` for each, a link with `to="/url"`, the recommended one `kind="primary"` |
| short texts, such as questions | `c.Grid(sections, columns=2)` with a `section(h3(name), p(text))` for each |
| the opening | `c.Hero(h1("Fresh bread at six"), p(text), button, side=c.Card(facts))`, with the name only in the bar. `side` is a picture, a few facts or fields. A long form is a `section` below |
| a part that stands out | `c.Band(h2(name), p(text))`, dark with `invert=True` |
| names with a price, a state or a button | `c.List(rows)` with a `c.Item(name, note=text, side=price)` for each |
| a few values to compare | `c.BarChart({"Jan": {"2025": 40, "2026": 75}}, format="{:,} kWh")` or `{"School": 37}` |
| a part that updates itself | `div(table, id="open", hx_get="/orders", hx_trigger="every 30s", hx_select="#open", hx_disinherit="*")`. The handler returns the whole page |
| two parts, below each other on a phone | `c.Switcher(left, right)`, or with a narrow one `c.WithSidebar(content, c.Sidebar(facts))` |
| a few buttons or labels, a few lines | `c.Cluster(buttons, gap="xs")`, `c.Stack(lines, gap="xs")` |
| records | `c.Table(rows, empty="No orders.")` from dictionaries. `sort={"Total": "total"}, url=request.url` makes links to `?sort=-total`, you sort the rows |
| labels and their values, a large number | `c.Pairs({"Price": "€120"})`, `c.Stat("310 kWh", note="4 % less", kind="danger")` |
| a state, a sentence nobody may miss | `c.Badge("Not paid", kind="danger")`, `c.Message("Owes 14 EUR", kind="warning")` |
| views of a list | `c.Cluster(links)` with a `c.ButtonLink("Open 7", to="?view=open")` for each, the current one `kind="primary"` |
| choices in a form | `field("size", options={"s": "Small"})`, also with `type="radio"`. Others are `checkbox`, `textarea` |

Plain elements look finished. One class of your own CSS wins.

## Elements

`ludic.html` has every HTML element under its own name, only `del` is `del_`.

```python
from ludic.html import a, b, div, li, p, ul

name, items = "Ann", ["One", "Two"]

p(t"Hello {b(name)}, it costs {1234.5:,.2f}.")
# → <p>Hello <b>Ann</b>, it costs 1,234.50.</p>

div(ul(li(item) for item in items), None if items else p("Nothing here."))
# → <div><ul><li>One</li><li>Two</li></ul></div>

a("Home", href=t"/{name}", class_="link", title=None)
# → <a href="/Ann" class="link">Home</a>
```

- **Text with elements inside** is a t-string or separate children, never an f-string.
- **Texts are always escaped.** `Safe("<b>trusted</b>")` from `ludic.types` is not, so nothing from users.
- **JavaScript with a value** is a t-string without quotes around it, `on_click=t"greet({name})"`, never an f-string.
- **`None` leaves out** an attribute or a child.
- **All attributes** of HTML, htmx and ARIA work, with `_` for `-`: `hx_get`, `aria_label`. Words of Python are `class_`, `for_`. Other names go to `attrs={"@click": "open"}`.
- `dataset={"id": 1}`, `classes=["a", "b"]`, `style={"color": "red"}`, `hx_vals={"id": 7}`.

## Your own component

A function is often enough. A class has styles:

```python
from typing import NotRequired

from ludic import Attrs, Component
from ludic.html import article, h2, style
from ludic.types import AnyChildren


class NoteAttrs(Attrs):
    heading: NotRequired[str | None]


class Note(Component[AnyChildren, NoteAttrs]):
    classes = ["note"]
    styles = style.use(lambda theme: {".note": {"padding": theme.sizes.m}})

    def render(self) -> article:
        heading = self.attrs.get("heading")
        return article(h2(heading) if heading else None, *self.children)


Note("Water them.", heading="Plants")
# → <article class="note"><h2>Plants</h2>Water them.</article>
```

- `render()` returns one element, or `ludic.Blank(...)` with more or a text.
- To accept `id`, `class_`, `hx_*` and others, inherit from `GlobalAttrs` instead of `Attrs` and pass them on: `article(..., **self.attrs_for(article))`.

## Handlers

`LudicApp` is a Starlette application with `@app.get`, `post`, `put`, `patch`, `delete`. `FormData`, `Headers` and `QueryParams` are in `ludic.web.datastructures`.

| Parameter | Value |
|---|---|
| `q: str = ""`, `page: int = 1` | `?q=ann&page=2`, converted, 400 if it is wrong. In the path 404: `forms.md` |
| `tag: list[str] = []` | all values of `?tag=a&tag=b` |
| `_admin: bool = False` | only from your code. A visitor can set all others with a default |
| `params: QueryParams`, `headers: Headers` | all of them |
| `data: Parser[Book]` | a form, checked and converted, also one with `method="get"` |
| `form: FormData` | a form as it was sent |

| Return value | Response |
|---|---|
| an element, a list of them, a t-string, `Safe` | HTML, status 200 |
| `element, 404`, `element, 201, {"HX-Trigger": "saved"}` | HTML with them |
| `None` | 204, htmx changes nothing. For `DELETE` from htmx, the same as `[]` |
| `[]` | the target is removed |

A handler with `@app.exception_handler(404)` makes the page for a `NotFoundError`. For others, raise `ClientError("Taken", status_code=409)`.

## Links

`request.url_path_for(book, id=1)` takes the handler itself and quotes the parameters. Add a query after it, with `urllib.parse.urlencode` for values from users. What has no function has a name: `request.url_path_for("static", path="style.css")`. Do not use `request.url_for(...)`, its host is from the client.

## Check your work

1. **mypy 2.0 or newer with `plugins = ["ludic.mypy_plugin"]`** in `[tool.mypy]`. Only the plugin checks your own components.
2. **Tests** with `TestClient(app)` from `starlette.testclient`. In pytest, read the warnings at the end. Elsewhere, `LudicApp(debug=True)` shows them.

## More in `references`

| File | Open it only when |
|---|---|
| `components.md` | you use a component |
| `forms.md` | a form has files, or edits a record |
| `editable-tables.md` | one form edits many rows |
| `endpoints.md` | you write an `Endpoint` |
| `fastapi.md` | the project uses FastAPI |
| `django.md` | the project uses Django or Jinja2 |
| `themes.md` | you change a look, or add a dark mode |
| `layout-classes.md` | you change the space or width of a layout |
| `linked-styles.md` | a proxy or CSP blocks styles |
| `absolute-urls.md` | URLs need a domain, or there is a proxy |
| `javascript-css.md` | JavaScript or CSS has values in it |
| `untrusted-html.md` | users write HTML |
| `htmx-4.md` | the application uses htmx 4, or will |
| `svg.md` | an icon, a chart without bars |
| `custom-elements.md` | you use web components |
| `type-checkers.md` | a type checker reports correct code |
| `compiled.md` | a page with hundreds of rows is slow |
| `old-versions.md` | Ludic is 1.6 or older |
