# `Endpoint`: one resource, one class

An `Endpoint` is a component with a route. `render()` makes its HTML, and the class methods `get`, `post`, `put`, `patch` and `delete` handle requests. They take and return the same as other handlers, usually an instance of the class. So the resource looks the same in a page and in the answer to htmx.

```python
from typing import NotRequired, Self, override

from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.catalog.forms import InputField
from ludic.html import button, form
from ludic.web import Endpoint, LudicApp
from ludic.web.datastructures import FormData
from ludic.web.exceptions import NotFoundError

app = LudicApp()


class RoomAttrs(Attrs):
    id: str
    name: str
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
    async def put(cls, id: str, data: FormData) -> Self:
        name = str(data.get("name", "")).strip()
        if not name:
            return cls(id=id, name=name, error="Enter a name.")
        ROOMS[id] = {"id": id, "name": name}
        return cls(**ROOMS[id])

    @override
    def render(self) -> form:
        name, error = self.attrs["name"], self.attrs.get("error")
        return form(
            InputField(label="Name", name="name", value=name, error=error),
            button("Save"),
            hx_put=self.url_for(Room).path,
        )


def test_room() -> None:
    client = TestClient(app)
    assert 'hx-put="/rooms/1"' in client.get("/rooms/1").text
    assert "Enter a name." in client.put("/rooms/1", data={"name": " "}).text
```

- `self.url_for(Room)` takes the parameters of the path from `self.attrs`, if the other endpoint has the same class of attributes. Otherwise pass them: `self.url_for(Other, id="1")`. **Always take its `.path`**, the whole address contains the host that the client sent. Add a query after it.
- In a handler, `request.url_path_for(Room, id="1")` gives the path.
- `self.url_for` and `self.request` work only in a response of the application, not with `.to_html()` alone.
- `self.lazy_load(Room, id="1")` renders a place that htmx fills after the page is loaded.
- A method named like one of HTTP, such as `options` or `head`, answers to requests. Give a helper another name.
- To put a room into a page, create it: `page("Rooms", Room(**ROOMS["1"]))`.
