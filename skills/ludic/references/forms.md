# Forms

`Fields` makes the fields one by one, each with its label, its value and its error:

```python
from collections.abc import Mapping

from ludic import catalog as c
from ludic.html import button

COUNTRIES = {"cz": "Czechia", "sk": "Slovakia"}


def order_form(values: object, errors: Mapping[str, str]) -> c.Form:
    field = c.Fields(values, errors)
    problem = c.Message(errors["form"], kind="danger") if "form" in errors else None
    ways = {"post": "By post", "shop": "In the shop"}
    return c.Form(
        problem,
        field("email", type="email", autocomplete="email"),
        field("country", options=COUNTRIES),
        field("delivery", type="radio", options=ways),
        field("note", type="textarea", rows=4),
        field("terms", type="checkbox", label="I agree"),
        button("Order"),
        id="order",
        method="post",
        refresh=["order"],
    )


def test_order_form() -> None:
    errors = {"email": "Enter your e-mail.", "form": "We are closed."}
    text = order_form({"country": "sk", "note": "Ring twice."}, errors).to_html()
    assert "Enter your e-mail." in text and "We are closed." in text
    assert '<option value="sk" selected="selected">' in text
```

- The values are a dictionary, an object, `request.query_params` or `data.form_data`. The label is made from the name.
- `value=1` and `checked=True` are only the default, for a name without a value.
- `autofocus=True` is only for a field at the top of the page. On a phone, the page scrolls down to it, over everything before.
- A message for the whole form, here `errors["form"]`, has no field, so show it yourself.
- **`refresh`** changes only the elements with these ids. The handler returns the whole page as always, so the form also works without JavaScript. After a redirect to a page without these ids, the browser goes there.
- With `method="get"` and `refresh`, the form is sent while a person types, and the address changes too.
- **The Enter key** presses the first button of a form. If that is a choice, such as one of several rooms, write `button(hidden=True)` as the first child. The key then sends the form without a choice.

## A form from a class

One `TypedDict` can describe the fields too. `create_fields` makes all of them, and `Parser` reads them. This one edits a record, and has a select, a checkbox and a check of the whole form:

```python
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Annotated, Any

from ludic.attrs import Attrs
from ludic.catalog.forms import FieldMeta, create_fields
from ludic.catalog.messages import MessageSuccess
from ludic.html import button, form
from ludic.web import LudicApp, Request
from ludic.web.parsers import Parser, ValidationError
from starlette.testclient import TestClient

app = LudicApp()


class Size(StrEnum):
    SMALL = "s"
    LARGE = "l"


class OrderForm(Attrs):
    email: Annotated[str, FieldMeta(type="email", attrs={"required": True})]
    size: Annotated[
        Size,
        FieldMeta(
            kind="select",
            attrs={"options": [{"value": s, "label": s.name.title()} for s in Size]},
        ),
    ]
    until: Annotated[date | None, FieldMeta(label="Deliver until", type="date")]
    gift: Annotated[bool, FieldMeta(kind="checkbox")]


@dataclass
class Order:
    email: str
    size: Size
    until: date | None = None
    gift: bool = False


ORDERS = {1: Order("ann@example.com", Size.SMALL)}


def order_form(
    request: Request, id: int, data: Any, errors: Mapping[str, str] | None = None
) -> form:
    return form(
        *create_fields(data, spec=OrderForm, errors=errors, all_fields=True),
        button("Save"),
        hx_post=request.url_path_for(save_order, id=id),
    )


@app.get("/orders/{id:int}")
def edit_order(request: Request, id: int) -> form:
    return order_form(request, id, ORDERS[id])


@app.post("/orders/{id:int}")
def save_order(
    request: Request, id: int, data: Parser[OrderForm]
) -> form | MessageSuccess:
    try:
        values = data.validate()
        if values["gift"] and not values["until"]:
            raise ValidationError(errors={"until": "A gift needs a date."})
    except ValidationError as error:
        return order_form(request, id, data.form_data, error.errors)
    ORDERS[id] = Order(**values)
    return MessageSuccess("Saved.")


def test_errors() -> None:
    client = TestClient(app)
    sent = {"email": "bob@example.com", "size": "x", "until": "soon"}
    text = client.post("/orders/1", data=sent).text
    assert "Choose one of the options." in text and "Enter a date." in text
    assert 'value="bob@example.com"' in text
    sent = {"email": "bob@example.com", "size": "l", "until": "", "gift": "on"}
    assert "A gift needs a date." in client.post("/orders/1", data=sent).text
    client.post("/orders/1", data=sent | {"until": "2027-01-31"})
    assert ORDERS[1].until == date(2027, 1, 31)
```

- **`create_fields`** takes a dictionary, an object or `data.form_data`, and makes a field for every key with `FieldMeta`. Without data, the fields are empty. **`all_fields=True` is for a record with missing values**, which have no field otherwise.
- **`errors`** has a message for each wrong field by its name. A message with another key, such as `errors={"form": "Wrong password."}`, is above the first field.
- Passwords and files are always empty in the form that is shown again.
- **Every key of the class can come from the visitor**, also one that is not in your form. So a price or the id of a user does not belong there.
- If nobody catches the `ValidationError`, the response is a plain text with the status 400 and all messages, such as `places: Enter a whole number.`

## A form in the address

With `method="get"`, the values are in the query, so a person can send the link to somebody. `Parser` reads them from there in a handler with `@app.get`:

```python
from collections.abc import Mapping
from typing import Annotated

from ludic import catalog as c
from ludic.attrs import Attrs
from ludic.html import button, div
from ludic.web import LudicApp
from ludic.web.parsers import Parser, ValidationError, not_empty
from starlette.testclient import TestClient

app = LudicApp()


class Move(Attrs):
    city: Annotated[str, not_empty]
    rooms: int
    lift: bool


def price_page(values: object, errors: Mapping[str, str], price: str = "") -> div:
    field = c.Fields(values, errors)
    return div(
        c.Stat(price, note="without tax") if price else None,
        c.Form(
            field("city"),
            field("rooms", type="number"),
            field("lift", type="checkbox"),
            button("Show the price"),
            method="get",
        ),
    )


@app.get("/price")
def show_price(data: Parser[Move]) -> div:
    if not data.form_data:
        return price_page({}, {})  # Nobody has sent the form yet
    try:
        move = data.validate()
    except ValidationError as error:
        return price_page(data.form_data, error.errors)
    price = move["rooms"] * (90 if move["lift"] else 120)
    return price_page(data.form_data, {}, price=f"€{price}")


def test_price() -> None:
    client = TestClient(app)
    assert "€180" in client.get("/price?city=Brno&rooms=2&lift=on").text
    assert "Enter a whole number." in client.get("/price?city=Brno&rooms=x").text
    assert "Fill in" not in client.get("/price").text
```

If the same handler is also there for `post`, `put`, `patch` or `delete`, `data` is empty for a `GET`. Otherwise a link on another website could send the form.

## The types

| Declared | Empty field | Field is missing |
|---|---|---|
| `str` | `""` | error |
| `int`, `float`, `Decimal`, `date`, `datetime`, `time`, `UUID`, an `Enum`, `Literal` | error | error |
| one of them with `\| None`, also `str \| None` | `None` | error |
| `bool` | `False` | `False`, as for a checkbox that is not ticked |
| `list[int]` and others | error | `[]`, as when nothing is chosen |
| `list[str]` | `[""]` | `[]` |
| `list[UploadFile]` | `[]` | `[]` |
| `UploadFile` | error | error |
| `UploadFile \| None` | `None` | error |
| `NotRequired[...]` | no key, but `""` for `str` | no key |

**A `str` can be empty.** `Annotated[str, not_empty]`, from `ludic.web.parsers`, needs more than spaces, and its field is `required` if `Fields` or `create_fields` know the class: `Fields(values, errors, spec=OrderForm)`.

For a check or another type, add a function:

```python
from typing import Annotated

from ludic.attrs import Attrs
from ludic.web.parsers import ValidationError

def positive(value: int) -> int:
    if value < 1:
        raise ValidationError("Enter a number above 0.")
    return value

class Booking(Attrs):
    places: Annotated[int, positive]
```

**It gets what its first parameter says**: here the number, the text for a `str` or without a type, `False` for a `bool` that is not ticked, `None` for an empty field if it takes `None`, and all values for a `list[str]`, `Sequence[str]` or `set[str]`. `FieldMeta(parser=positive)` is the same, and more functions run one after another. The last one returns a value of the field: a function for a `str` with `-> int` is an error. What it returns is finished, so read JSON with a function that runs the checks too and says `-> list[Row]`.

In a union, such as `int | str`, the first type that takes the value wins. A `str` without a function takes every text, so write it last.

## Values from the address

Parameters of a handler are converted by the same types and functions, from the query and from the path. In the path, a function can also return an object, so the handler does not begin with `game = get_game(id)`:

```python
from datetime import date
from typing import Annotated

from ludic.html import p
from ludic.web import LudicApp
from ludic.web.exceptions import NotFoundError

app = LudicApp()

class Game:
    def __init__(self, name: str) -> None:
        self.name = name

GAMES = {"chess": Game("Chess")}

def get_game(id: str) -> Game:
    if id not in GAMES:
        raise NotFoundError("No such game")
    return GAMES[id]

@app.get("/games/{game}/{day}")
def show_game(game: Annotated[Game, get_game], day: date, seats: int = 1) -> p:
    return p(t"{game.name} on {day:%d %B} for {seats}")
```

- The link has the text of the path and not the object: `request.url_path_for(show_game, game="chess", day=date(2026, 1, 5))`.
- In the path, everything that does not fit is an error 404: `/games/chess/monday`, a `ValidationError`, a `ValueError`, a `KeyError`, or `None` from the function. In the query, it is an error 400. A `NotFoundError` or a `ForbiddenError` of the function stays as it is in both. A function does not check a default value.
- The function is not `async`. In a handler with `async def`, a slow one stops all other requests, so load the object in the handler there.
- It runs before the decorators of the handler. If people without a login must not learn what exists, load the object in the handler.

## The fields

- `FieldMeta(kind=...)` is `input`, `textarea`, `checkbox` or `select`. `type` is the one of the `input`, such as `number`, `password`, `file`, `hidden` or `datetime-local`. Each of these words also works in the other one. Without it, a field is a `text`, also for an `int`.
- `label` is made from the key. `attrs` are other attributes, such as `{"min": 1}`. Prices need `{"step": "any"}`. `error_message` replaces the message of Ludic.
- A `select` shows an empty option if the record has no value. Its text is the `placeholder`, or "–". With `"multiple": True` in `attrs`, it fits a `list[...]`.
- Remove the time zone of a `datetime` for `datetime-local`, browsers do not show it.
- **Options from a database** change, but `FieldMeta` is created only once. Write such a field with `Fields`, for example `Fields(data, errors, spec=OrderForm)("country", options=countries)`, which takes the label from the class. The class has `Annotated[int, parse_country]`.
- The `id` of a field is its `name`, only a hidden one has none. If a page has two forms with the same names, give the fields another one: `attrs={"id": "new-email"}`.

## Options

`Fields` creates one field at a time, with its value, its label and its error. The same `options` work in `FieldMeta`:

```python
from collections.abc import Mapping
from typing import Any

from ludic.catalog.forms import Fields, Form, Option
from ludic.html import button


def booking_form(data: Any = None, errors: Mapping[str, str] | None = None) -> Form:
    field = Fields(data, errors)
    return Form(
        field("size", options={"s": "Small", "l": "Large"}, type="radio"),
        field(
            "day",
            options=[
                Option("Thursday 15 October, full", value="2026-10-15", disabled=True),
                ("2026-10-16", "Friday 16 October"),
            ],
        ),
        field(
            "shift",
            options={
                "Morning": {"8": "8 to 10", "10": "10 to 12"},
                "Afternoon": {"13": "13 to 15"},
            },
            placeholder="When can you come?",
        ),
        button("Book"),
        method="post",
    )


def test_options() -> None:
    html = booking_form().to_html()
    assert '<option value="">When can you come?</option>' in html
    assert '<optgroup label="Morning">' in html and html.count("disabled=") == 1
```

- **`options`** is a dictionary of texts by their values, or a list of texts, pairs and `Option`. All of them also work with `type="radio"`, and there `Item("By post", note="Two days", side="€4.50")` is a row with a price.
- **A choice that nobody can take** is an `Option` with `disabled=True`. Browsers do not send it, so check it in the handler too, and leave `disabled` out if the record has this value.
- **A group** is a dictionary or a list in the dictionary, only in a select.
- With a **`placeholder`**, a new form starts with the empty option. Without one, it starts with the first option.

## Files

```python
from starlette.datastructures import UploadFile
from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.html import p
from ludic.web import LudicApp
from ludic.web.parsers import Parser

app = LudicApp()


class PhotoForm(Attrs):
    tags: list[str]
    photo: UploadFile | None


@app.post("/photos")
async def add_photo(data: Parser[PhotoForm]) -> p:
    values = data.validate()
    size = len(await values["photo"].read()) if values["photo"] else 0
    return p(t"{len(values['tags'])} tags, {size} bytes")


def test_photo() -> None:
    files = {"photo": ("a.png", b"123")}
    response = TestClient(app).post("/photos", data={"tags": ["a", "b"]}, files=files)
    assert response.text == "<p>2 tags, 3 bytes</p>"
```

A `form` with a file needs `enctype="multipart/form-data"`, `Form` of the catalog adds it by itself. Check the size, the type and the name of a file yourself.
