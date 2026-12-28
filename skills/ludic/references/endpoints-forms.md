# Endpoints and forms

## An endpoint: one resource, one class

An `Endpoint` is a component with a route. `render()` makes its HTML, and the class methods `get`, `post`, `put`, `patch` and `delete` handle requests. They get the same arguments as functions with `@app.get` and usually return an instance of the class. So the resource looks the same in a page and in the answer to htmx.

```python
from typing import NotRequired, Self, override

from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.forms import Form, InputField
from ludic.html import p
from ludic.web import Endpoint, LudicApp
from ludic.web.exceptions import NotFoundError
from ludic.web.parsers import Parser

app = LudicApp()


class RoomForm(Attrs):
    name: str


class RoomAttrs(RoomForm):
    id: str
    error: NotRequired[str]


ROOMS: dict[str, RoomAttrs] = {"1": {"id": "1", "name": "Attic"}}


@app.endpoint("/rooms/{id}")
class Room(Endpoint[RoomAttrs]):
    @classmethod
    async def get(cls, id: str) -> Self:
        if id not in ROOMS:
            raise NotFoundError("No such room")
        return cls(**ROOMS[id])

    @classmethod
    async def put(cls, id: str, data: Parser[RoomForm]) -> Self | tuple[Self, int]:
        if id not in ROOMS:
            raise NotFoundError("No such room")
        name = data.validate()["name"].strip()
        if not name:
            return cls(id=id, name=name, error="Enter a name."), 422
        ROOMS[id] = {"id": id, "name": name}
        return cls(**ROOMS[id])

    @override
    def render(self) -> Form:
        error = self.attrs.get("error")
        return Form(
            InputField(label="Name", name="name", value=self.attrs["name"]),
            [p(error, role="alert")] if error else [],
            ButtonPrimary("Save", type="submit"),
            hx_put=self.url_for(Room).path,
            hx_swap="outerHTML",
        )


def test_empty_name() -> None:
    response = TestClient(app).put("/rooms/1", data={"name": " "})
    assert response.status_code == 422
    assert "Enter a name." in response.text
```

- `self.url_for(Room)` takes the parameters of the path from `self.attrs`, if the other endpoint has the same class of attributes. Otherwise pass them: `self.url_for(Other, id="1")`.
- **Always take `.path` of it.** The whole URL contains the `Host` header, which the client can forge. Add a query after `.path`, which leaves it out.
- `self.url_for` and `self.request` work only in a response of the application, not with `.to_html()` alone.
- In a handler, `request.url_path_for(Room, id="1")` gives the path. `self.lazy_load(Room, id="1")` renders a place that htmx fills after the page is loaded.

## Errors of a form in htmx 2

htmx 2 ignores the content of responses with 4xx and 5xx. Allow it in the `Head` of the page. This replaces the default of Ludic, so repeat the default swap:

```python
from ludic.catalog.pages import Head

Head(
    title="Rooms",
    htmx_config={
        "defaultSwapStyle": "outerHTML",
        "responseHandling": [
            {"code": "204", "swap": False},
            {"code": "...", "swap": True},
        ],
    },
)
```

htmx 4 shows them without this. A `raise ClientError("Taken", status_code=409)` from `ludic.web.exceptions` answers with a plain text, so return the element with the status to show HTML.

## Reading a form

`Parser[RoomForm]` reads the keys of the `TypedDict` and ignores the others. The values are texts. For another type, add a function that converts the text:

```python
from typing import Annotated, NotRequired

from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.html import p
from ludic.web import LudicApp
from ludic.web.datastructures import FormData
from ludic.web.parsers import Parser

app = LudicApp()


class OrderForm(Attrs):
    amount: Annotated[int, int]
    gift: Annotated[NotRequired[bool], bool]


@app.post("/orders")
async def create_order(data: Parser[OrderForm], form: FormData) -> p:
    order = data.validate()
    gift = " as a gift" if order.get("gift", False) else ""
    return p(t"{order['amount']}{gift}, {len(form.getlist('color'))} colors")


def test_order() -> None:
    client = TestClient(app)
    response = client.post("/orders", data={"amount": "2", "color": ["red", "blue"]})
    assert response.text == "<p>2, 2 colors</p>"
    response = client.post("/orders", data={"amount": "2", "gift": "on"})
    assert response.text == "<p>2 as a gift, 0 colors</p>"
    assert client.post("/orders", data={"amount": "two"}).status_code == 400
```

- **Checkboxes:** the browser sends `on` for a ticked one and nothing for the others. So the key is `NotRequired`, and it needs `bool` as the function too. `Annotated` must be outside, because `NotRequired[Annotated[...]]` ignores the function.
- **Empty fields** are sent as `""`, which is a valid text. Check it yourself.
- **More values with one name**, such as checkboxes or `select(multiple=True)`: `form.getlist("color")`. `Parser` gives only the last one.
- A wrong or missing value is a `ValidationError`, which answers with the status 400 and a plain text. To show it in the form, take the values as `str` and check them in the handler.

**Files:** read them from the request. In a parameter of the type `FormData`, they are already closed.

```python
from starlette.datastructures import UploadFile
from starlette.testclient import TestClient

from ludic.html import p
from ludic.web import LudicApp, Request
from ludic.web.exceptions import BadRequestError

app = LudicApp()


@app.post("/photos")
async def upload(request: Request) -> p:
    async with request.form() as form:
        photo = form.get("photo")
        if not isinstance(photo, UploadFile):
            raise BadRequestError("Choose a file")
        content = await photo.read()
    return p(t"{photo.filename}: {len(content)} bytes")


def test_upload() -> None:
    response = TestClient(app).post("/photos", files={"photo": ("a.png", b"123")})
    assert response.text == "<p>a.png: 3 bytes</p>"
```

The form needs `enctype="multipart/form-data"`, or `hx_encoding="multipart/form-data"` with htmx.

## Fields from a `TypedDict`

`create_fields` makes a field from every key with `FieldMeta`, and `create_rows` a column from every key with `ColumnMeta`. Keys without them are left out.

```python
from typing import Annotated

from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.forms import FieldMeta, Form, create_fields
from ludic.catalog.tables import ColumnMeta, Table, create_rows
from ludic.web import LudicApp
from ludic.web.parsers import ListParser

app = LudicApp()


class PlantAttrs(Attrs):
    name: Annotated[str, FieldMeta(label="Name")]
    notes: Annotated[str, FieldMeta(kind="textarea")]


plant: PlantAttrs = {"name": "Fern", "notes": ""}
Form(*create_fields(plant, spec=PlantAttrs), ButtonPrimary("Save", type="submit"))


class RowAttrs(Attrs):
    id: Annotated[str, ColumnMeta(identifier=True)]
    name: Annotated[str, ColumnMeta(label="Name", kind=FieldMeta(label=None))]


@app.put("/plants")
async def update(data: ListParser[RowAttrs]) -> Table:
    rows = data.validate()
    return Table(*create_rows(rows, spec=RowAttrs, include_id_column=False))


def test_update() -> None:
    form = {"name:id:1": "Fern", "name:id:2": "Ivy"}
    response = TestClient(app).put("/plants", data=form)
    assert 'name="name:id:2"' in response.text
```

- `create_fields` leaves out keys that are missing or `None`. Pass `""` for an empty field.
- `FieldMeta(kind=...)` is `input`, `textarea`, `checkbox` or `select`, the last one with `attrs={"options": [{"value": "r", "label": "Red"}]}`.
- `ListParser` reads a form that edits many rows, with names such as `name:id:1`, as `create_rows` writes them.
- The `id` of a field is its `name`. If the page has more fields with one name, give them an `id`, and the label follows it.
