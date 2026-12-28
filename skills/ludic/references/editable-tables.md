# One form that edits many rows

`create_rows` makes the rows of a `Table` with a field in every cell, and `ListParser` reads them. The columns are the keys with `ColumnMeta`:

```python
from typing import Annotated

from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.forms import FieldMeta, Form
from ludic.catalog.tables import ColumnMeta, Table, create_rows
from ludic.web import LudicApp, Request
from ludic.web.parsers import ListParser

app = LudicApp()


class Plant(Attrs):
    id: Annotated[int, ColumnMeta(identifier=True)]
    name: Annotated[str, ColumnMeta(label="Name", kind=FieldMeta(label=None))]


PLANTS: dict[int, Plant] = {1: {"id": 1, "name": "Fern"}, 2: {"id": 2, "name": "Ivy"}}


@app.get("/plants")
def plants(request: Request) -> Form:
    rows = create_rows([*PLANTS.values()], spec=Plant, include_id_column=False)
    url = request.url_path_for(save_plants)
    return Form(Table(*rows), ButtonPrimary("Save"), hx_put=url)


@app.put("/plants")
def save_plants(request: Request, data: ListParser[Plant]) -> Form:
    for plant in data.validate():
        PLANTS[plant["id"]] = plant
    return plants(request)


def test_plants() -> None:
    client = TestClient(app)
    assert 'name="name:id:2"' in client.get("/plants").text
    form = {"name:id:1": "Fern", "name:id:2": "Rose"}
    assert 'value="Rose"' in client.put("/plants", data=form).text
```

- The names of the fields are the column, the key of the identifier and its value.
- A column without `kind` is only text. For other elements in a cell, write the `TableRow` by hand.
- `ListParser` stops at the first error and does not read lists and files. If nobody catches its `ValidationError`, the response is a plain text with the status 400.
- For rows that are edited one by one, give each row its own handler instead.
