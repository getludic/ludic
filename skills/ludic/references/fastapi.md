# Ludic in FastAPI

`pip install "ludic[fastapi]"`

Pages, components and fragments are the same as in a `LudicApp`, and handlers return the same: an element, a list of them, a t-string, a status or headers in a tuple. Everything else is JSON, as usual.

```python
from typing import Annotated

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.testclient import TestClient

from ludic.attrs import Attrs
from ludic.catalog.forms import FieldMeta, create_fields
from ludic.contrib.fastapi import add_ludic
from ludic.html import button, form, p
from ludic.web import Request
from ludic.web.parsers import Parser, ValidationError

app = FastAPI()
add_ludic(app)


class Book(Attrs):
    title: Annotated[str, FieldMeta()]
    year: Annotated[int, FieldMeta(type="number")]


@app.get("/books/{id}")
def show_book(id: int) -> p | tuple[p, int]:
    return p("Emma") if id == 1 else (p("There is no such book."), 404)


@app.post("/books")
def add_book(request: Request, data: Parser[Book]) -> form | RedirectResponse:
    try:
        data.validate()
    except ValidationError as error:
        fields = create_fields(data.form_data, spec=Book, errors=error.errors)
        url = request.url_path_for(add_book)
        return form(*fields, button("Add"), hx_post=url)
    return RedirectResponse(request.url_path_for(show_book, id=1), 303)


@app.delete("/books/{id}")
def delete_book(id: int) -> None:
    """htmx removes the target."""


def test_books() -> None:
    client = TestClient(app)
    assert client.get("/books/2").status_code == 404
    response = client.post("/books", data={"title": "Emma", "year": "x"})
    assert "Enter a whole number." in response.text
    response = client.post("/books", data={"title": "Emma", "year": "1815"})
    assert response.text == "<p>Emma</p>"
```

- `add_ludic(app)` comes before the first route. Every `APIRouter` needs its class: `APIRouter(route_class=LudicRoute)`, from `ludic.contrib.fastapi`. A route without it is an error if its return type is an element. Without a return type, it sends JSON with a `LudicWarning`.
- An exception handler returns the same as a route, with the status of the exception: `@app.exception_handler(404)` and `def not_found(request: Request) -> HtmlPage`. Errors without a handler of your own are JSON.
- Take `Request` from `ludic.web`. Its `url_path_for` accepts a handler, also of an included router.
- `Endpoint` works only in a `LudicApp`. Everything else about parameters is as usual in FastAPI, also `status_code=201` and `response: Response`.
- Write the return type. An empty list is JSON without it, and `None` is `null` for requests that are not from htmx.
- To leave the page as it is, return `None, 204`.
- With `FastAPI(debug=True)`, `add_ludic` turns on the warnings about mistakes in pages.
- `add_ludic` also serves the styles, so that they are not in every page. See [linked-styles.md](linked-styles.md).
