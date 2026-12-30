# Ludic 1.6 and older

If the project allows it, update Ludic. Otherwise write what works in its version. Every part below is for that version **and all older ones**, so read down to yours.

**Security:** everything older than 1.6.0 and 0.5.29 has [known security bugs](https://github.com/getludic/ludic/security/advisories), so update at least to one of these two.

## 1.6

After an update from 1.6, a finished application looks different. `set_default_theme(LightTheme(look="1.6", colors=...))` gives its old look back, until Ludic 2.0. Do not use it for a new page.

- **Not there yet:** `ludic.catalog` has no names, so import from the modules, `from ludic.catalog.tables import Table`. There is no `Band`, `Badge`, `Reel`, `Stat`, `Pagination` and `Fields`, no `invert` of `NavBar`, and no `kind` of `Card`, `Button`, `ButtonLink` and `Message`: write `ButtonPrimary` and `MessageSuccess`, and for a link `ButtonLink(..., classes=["primary"])`.
- `Form` has no `refresh`, `Navigation` takes only `NavItem(..., active=True)` and no `current`, `Pairs` needs `items={...}`, `Tabs` needs `Tab(..., label="First")`, and `Table` takes only `TableHead` and `TableRow`, no dictionaries, `sort` and `empty`.
- Layouts take no values such as `gap`, `justify` and `columns`. They have classes: `Cluster(..., classes=["justify-space-between"])`, `Stack(..., classes=["small"])`.
- **The address** fills only parameters with `X | None`, always with a text. Write `page: str | None = None` and convert it. With `page: int = 1`, the value is always 1. A parameter of the path is a text, or a number with `{id:int}`: write `day: str`, convert it, and raise `NotFoundError`. Functions in `Annotated` do not run. For a form with `method="get"`, write `Parser[Move](request.query_params)` in the handler, as a parameter it is empty.
- There is no `compact` of `HtmlPage` and no `ludic.svg`, and `hx_on_click` does nothing with htmx 4.
- Type checkers report numbers in CSS, so write `"margin": "0"`, and lists inside of lists, so unpack them: `[*first, *second]`.
- A theme has no `page_width`, and `Colors` no `card`: a card has the color of the page.
- **Themes** take objects from `ludic.styles.types` and no texts: `Color("#1d4ed8")`, `Size(1.1)`, `Header(size=Size(3))`. `Colors(...)` without a color has the one of `LightTheme`, also in a `DarkTheme`, so write all of them there. Give links a readable shade: `primary=ColorRange(["#276662", "#4ecdc4", "#dbf5f3"], text="#237a74")`.
- `Colors` has no `text`, `background`, `surface`, `line` and `mark`. They are `dark`, `white`, `light`, `light.darken(1)` and `warning.lighten(1)`. `Headers` has only `h1` to `h6`, and `Sizes() * 0.9` does not work.
- A theme has no `styles`, and its values are no CSS variables. Your class is often weaker than the selectors of the catalog, so put it twice: `.offer.offer`.
- **FastAPI, Starlette and Django** have no line for the styles: there is no `LinkedStyles`, and `LudicMiddleware` does nothing, so the styles are in every page.

## 1.5

```python
from typing import Any

from ludic import Blank
from ludic.html import a, li, p, ul

names: list[str] = ["Ann", "Bob"]
error: str | None = None

# Lists and generators as children show the source of the object. Unpack them:
ul(*(li(name) for name in names))
# → <ul><li>Ann</li><li>Bob</li></ul>

# None as a child shows the word None, also in a t-string:
p("Phone: ", error or "")
# → <p>Phone: </p>

# hx_vals and hx_headers need JSON as a text:
a("Next", hx_vals='{"page": 2}')
# → <a hx-vals="{&quot;page&quot;: 2}">Next</a>

# False in classes shows as the class "False":
active: Any = False
a("Home", classes=["link", *(["active"] if active else [])])
# → <a class="link">Home</a>

# aria_expanded, aria_pressed, aria_checked, aria_selected, draggable, spellcheck
# and contenteditable need a text, False leaves them out:
a("Logo", draggable="false")
# → <a draggable="false">Logo</a>

# Handlers return one element. Put more of them, t-strings and Safe into Blank:
Blank(*(li(name) for name in names))
# → <li>Ann</li><li>Bob</li>
```

- **Plain elements** have hardly any look and no space between them. Use the components of `ludic.catalog` instead: `H1`, `Paragraph`, `Link`, `List`, `Table`, `Form` with `InputField`, `ButtonPrimary`, all in `Center(Stack(...))`.
- **`data_id=1`** is lost in many components of the catalog, and mypy reports it. Write `dataset={"id": 1}`.
- **`hx_on_click`** and other events of htmx need `# type: ignore[call-arg]` for mypy. Some components of the catalog, such as `ButtonLink`, lose them.
- **Themes:** `theme.use(HtmlPage(...))` does not change the styles of the page, and `Head(theme=...)` does not change `self.theme` of components, so also call `set_default_theme`. `style(lambda theme: ...)` in a page fails with `KeyError: 'theme'`, it works only in `styles`.
- **Nested styles** know no `&` and no list with commas. Write whole selectors: `".note:hover": {...}`.
- **`None`** for an attribute is left out, but mypy and ty report it. In `TableRow`, it shows the word `None`.
- **Handlers:** for `None`, also from `DELETE`, htmx changes nothing. To remove the target, return `Blank()`. Handlers of exceptions cannot return a status. A handler has to take all parameters of the path, otherwise it gets none of them.
- **Addresses** are found by the name of the handler, so two handlers with the same name get the same one. The parameters are not quoted, so use `urllib.parse.quote(value, safe="")` for texts from users.
- **Phones:** `Head` has no viewport. Add `meta(name="viewport", content="width=device-width, initial-scale=1")` to its children.
- **Errors of a form:** `Parser` stops at the first one and has no `error.errors`. `create_fields` has no `errors` and `all_fields`, and makes no fields without data, so pass empty texts: `dict.fromkeys(Book.__annotations__, "")`. The fields ignore `error=`. Take the values as `str`, check them in the handler, and put the message into a `p` after the field.
- **Values in JavaScript and CSS** are not made safe, also not in t-strings. Write them into an attribute and read them there: `button("Hi", dataset={"name": name}, on_click="greet(this.dataset.name)")`. For an address from users, allow only `http` and `https`, because `javascript:` runs.
- **Forms:** `Parser` converts only with a function, `amount: Annotated[int, int]` or `color: Annotated[Color, Color]`. For more values with one name, use `form.getlist("color")` of `form: FormData`. For a checkbox, write `gift: Annotated[NotRequired[bool], bool]` and `.get("gift", False)`. In `NotRequired[Annotated[...]]`, the function is ignored. The message of a `ValidationError` in a function is not shown.
- **Files:** `Form` needs `enctype="multipart/form-data"`. Those in a parameter of the type `FormData` are closed. Read them in `async with request.form() as form:`.
- **`create_fields`** has no field for `NotRequired[Annotated[...]]`, write `Annotated[NotRequired[str], FieldMeta()]`. Type checkers know only the types `text`, `email`, `password` and `hidden` in `FieldMeta`, so write `InputField(type="number")` for others.
- **`create_rows`** shows a text such as "Name:Id:1" above each input. Write `FieldMeta(label=None, attrs={"aria_label": "Name"})`. Type checkers accept only a list of rows, `[*plants.values()]`.
- **`List(li("One"))`** puts the `li` into another one. Use `Item` from `ludic.catalog.lists`.
- `style={"background_color": "red"}` does nothing, write `"background-color"`.
- `img(...)`, `InputField(...)` and other elements that cannot have children are false, so write `if icon is not None` instead of `if icon`.
- `style.from_components(ButtonLink)` is empty, write `(Button, ButtonLink)`. `Form` also needs `Stack`, and `Hero` needs `Box`.
- **There is no `not_empty`** in `ludic.web.parsers`. Write a function that raises a `ValidationError`.
- **FastAPI** has no `add_ludic(app)`. Write `app.router.route_class = LudicRoute`. An exception handler returns `LudicResponse(page, 404)`.
- **FastAPI:** a handler that returns `(element, status)` or a list sends JSON. Return `LudicResponse(element, status)` from `ludic.contrib.fastapi`.
- **`Parser` in FastAPI** cannot be a parameter, the application does not start with it. Create it in the handler: `Parser[Book](await request.form())`. A file in it, also in a `LudicApp`, needs a function and `UploadFile` from `starlette.datastructures`, not from `fastapi`: `photo: Annotated[UploadFile, lambda file: file]`.
- **Navigation:** `NavItem(active=True)` changes only the look, not `aria-current`.
- **Django:** in 1.5.0 and older, a template needs `{{ element|safe }}`.
- **Lists of classes:** in 1.5.0 and older, rendering adds classes to the list in `classes=SMALL`. Pass a copy, `classes=[*SMALL]`.
- **Colors:** `ColorRange` has no `text=`, and the links of `LightTheme` are hard to read, so set a darker `primary`.
- **Warnings during development** report only unknown attributes, and only with `LudicApp(debug=True)` or `python -X dev`, not in pytest. Nothing reports the word `None`, elements in f-strings, fields without a label, a text in `id: int`, or a value that browsers do not accept, also in styles.

## 1.4

- **t-strings in attributes** show `Template(...)`. Use f-strings: `href=f"/people/{id}"`.
- **Formats and conversions** in t-strings, such as `{price:.2f}`, are ignored, and nested t-strings show `Template(...)`. Format the value before: `t"{f'{price:.2f}'}"`.
- There is no `compiled`, and there are no warnings during development.
- Pages of `LudicApp` contain the styles and do not link to them.
- ty reports `**attrs` with a wrong type once for every attribute.

## 1.3

- `None` as an attribute shows the text `None`. Leave it out: `**({"title": title} if title else {})`.
- `HtmlPage` ignores `lang`, and mypy reports it.
- `alt=""`, `sandbox=""` and other empty attributes are left out. So `iframe(sandbox="")` has **no** restrictions, write `sandbox="allow-forms"` or another token.
- The default of a query parameter is ignored: with `page: str | None = "1"`, a missing one is `None`.
- `id=` of `InputField` is replaced by its `name`, and `ChoiceField(id=...)` fails.
- `create_fields` has no field for `""`, `0` and `False`.
- mypy knows only some `aria_*` names, and does not check the attributes of an `Endpoint`. Pass the others in `attrs={"aria-invalid": "true"}`.
- ty reports the attributes of every component, also correct ones.
- There is no `python -m ludic.contrib.cem`.

## 1.2 and 1.1

- In 1.2.0 and 1.1, `Body(htmx_enabled=True)` loads the newest htmx, so set `htmx_version`.
- In 1.2, `Head` sets the default swap only for htmx 2.
- In 1.1, custom elements are not checked by mypy, and there is no `slot`.

## 1.0

- `Parser` ignores keys without a function: write `name: Annotated[str, str]`.
- There is no dark mode, `ColorSchemeToggle`, `NavBar`, `TableOfContents`, `Card`, `Tabs`, or `copy_button` of `CodeBlock`.

## 0.5

Ludic 0.5 is for Python 3.12 and 3.13, which have no t-strings. **Text with elements is an f-string there**, and Ludic renders the elements inside of it:

```python
from ludic.html import b, p

name = "Ann"
p(f"Hello {b(name)}!")  # f-string in Ludic 0.5
```

- Never change these to t-strings in a project with 0.5, and never write them in 1.x, where they show the tags as text.
- Fixes and some new features of 1.x are in later versions of 0.5 too, so look at the installed version, or try it. `Parser` needs `Annotated[str, str]` in 0.5.21 and older.
- To move to 1.x, update Python to 3.14 and change `f"` to `t"` where a text contains an element.
