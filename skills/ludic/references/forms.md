# Forms

One `TypedDict` describes the form. `create_fields` makes the fields from it, and `Parser` reads them. This one edits a record, and has a select, a checkbox and a check of the whole form:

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
- If nobody catches the `ValidationError`, the response is a plain text with the status 400.

## Fields written by hand

Plain elements give you all of the `id`, `label` and `aria-*`, and look the same in an `HtmlPage`. The `Parser` reads them too:

```python
from collections.abc import Mapping

from ludic.html import button, form, input, label, p


def email_form(value: str = "", errors: Mapping[str, str] | None = None) -> form:
    error = errors.get("email") if errors else None
    return form(
        label("E-mail", for_="email"),
        input(
            id="email",
            name="email",
            value=value,
            aria_invalid="true" if error else None,
            aria_describedby="email-error" if error else None,
        ),
        p(error, id="email-error") if error else None,
        button("Save"),
        method="post",
    )
```

`label(input(type="checkbox", name="gift"), "It is a gift")` is a line with a checkbox. Put a group of choices into `fieldset(legend("Color"), ...)`.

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

`Annotated[str, FieldMeta(parser=function)]` calls a function with the text for another check or type. It returns the value or raises `ValidationError("...")` with the message. `Annotated[int, function]` does the same for a key without a field.

## The fields

- `FieldMeta(kind=...)` is `input`, `textarea`, `checkbox` or `select`. `type` is the one of the `input`, such as `number`, `password`, `file`, `hidden` or `datetime-local`. Without it, a field is a `text`, also for an `int`.
- `label` is made from the key. `attrs` are other attributes, such as `{"min": 1}`. Prices need `{"step": "any"}`. `error_message` replaces the message of Ludic.
- A `select` begins with an empty option if no value is chosen. With `"multiple": True` in `attrs`, it fits a `list[...]`.
- Remove the time zone of a `datetime` for `datetime-local`, browsers do not show it.
- **Options from a database** change, but `FieldMeta` is created only once. Write such a field by hand after the others: `SelectField(..., error=errors.get("country"))`, with `Annotated[int, parse_country]` in the class. All fields of the catalog have `error`, and `None` shows nothing.
- The `id` of a field is its `name`. If a page has two forms with the same names, give the fields another one: `attrs={"id": "new-email"}`.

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

## Without JavaScript

Add `method="post"` and `action` with the same address, and return whole pages from both handlers. For htmx, set `hx_target="#content"` and `hx_select="#content"`, so it takes only this part of the page. After saving, return `RedirectResponse(url, 303)`, which works for both.
