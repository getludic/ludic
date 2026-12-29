# One form that edits many rows

`create_rows` makes the rows of a `Table` with a field in every cell, and `ListParser` reads them. The columns are the keys with `ColumnMeta`:

```python
from typing import Annotated

from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.catalog.forms import FieldMeta
from ludic.catalog.tables import ColumnMeta, Table, create_rows
from ludic.html import button, form
from ludic.web import LudicApp, Request
from ludic.web.parsers import ListParser

app = LudicApp()


class Plant(Attrs):
    id: Annotated[int, ColumnMeta(identifier=True)]
    name: Annotated[str, ColumnMeta(kind=FieldMeta())]


PLANTS: dict[int, Plant] = {1: {"id": 1, "name": "Fern"}, 2: {"id": 2, "name": "Ivy"}}


@app.get("/plants")
def plants(request: Request) -> form:
    rows = create_rows(PLANTS.values(), spec=Plant, include_id_column=False)
    url = request.url_path_for(save_plants)
    return form(Table(*rows), button("Save"), hx_put=url)


@app.put("/plants")
def save_plants(request: Request, data: ListParser[Plant]) -> form:
    for plant in data.validate():
        PLANTS[plant["id"]] = plant
    return plants(request)


def test_plants() -> None:
    client = TestClient(app)
    assert 'name="name:id:2"' in client.get("/plants").text
    sent = {"name:id:1": "Fern", "name:id:2": "Rose"}
    assert 'value="Rose"' in client.put("/plants", data=sent).text
```

- The names of the fields are the column, the key of the identifier and its value.
- A column without `kind` is only text. For other elements in a cell, write the `TableRow` by hand.
- `ListParser` stops at the first error and does not read lists and files. If nobody catches its `ValidationError`, the response is a plain text with the status 400.
- For rows that are edited one by one, give each row its own handler instead.
