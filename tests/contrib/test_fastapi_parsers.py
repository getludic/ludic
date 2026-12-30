"""Parsers as parameters of handlers in FastAPI."""

import functools
import inspect
from collections.abc import Callable
from string.templatelib import Template
from typing import Annotated, Any

import pytest
from fastapi import APIRouter, Depends, FastAPI, File, Form, Response, UploadFile
from fastapi.testclient import TestClient
from starlette.background import BackgroundTask
from starlette.datastructures import FormData

from ludic.attrs import Attrs
from ludic.contrib.fastapi import LudicRoute
from ludic.contrib.fastapi.routing import function_wrapper
from ludic.html import p
from ludic.web import Request
from ludic.web.parsers import ListParser, Parser, ValidationError
from ludic.web.responses import LudicResponse


class Book(Attrs):
    title: str
    year: int


class Row(Book):
    id: str


class BookParser(Parser[Book]):
    pass


def show(book: Book) -> p:
    return p(t"{book['title']} {book['year'] + 1}")


def add(data: Parser[Book]) -> p:
    return show(data.validate())


async def add_async(data: Parser[Book]) -> p:
    return show(data.validate())


def add_own(data: BookParser) -> p:
    return show(data.validate())


def add_string(data: "Parser[Book]") -> "p":  # noqa: UP037
    return show(data.validate())


def add_rows(data: ListParser[Row]) -> list[p]:
    return [show(row) for row in data.validate()]


def add_with_tag(tag: str, data: Parser[Book]) -> p:
    return show(data.validate())


def decorate(handler: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(handler)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return handler(*args, **kwargs)

    return wrapper


class Books:
    def add(self, data: Parser[Book]) -> p:
        return show(data.validate())

    async def __call__(self, data: Parser[Book]) -> p:
        return show(data.validate())


def create_client(handler: Any, path: str = "/", is_included: bool = False) -> Any:
    app = FastAPI()
    app.router.route_class = LudicRoute
    if is_included:
        inner, outer = (APIRouter(route_class=LudicRoute) for _ in range(2))
        inner.post(path)(handler)
        outer.include_router(inner)
        app.include_router(outer)
    else:
        app.post(path)(handler)
    return TestClient(app)


@pytest.mark.parametrize("is_included", [False, True])
@pytest.mark.parametrize(
    "handler",
    [
        *(add, add_async, add_own, add_string, decorate(add), Books().add, Books()),
        functools.partial(add_with_tag, "x"),
    ],
    ids=repr,
)
def test_parser_is_filled(handler: Any, is_included: bool) -> None:
    client = create_client(handler, is_included=is_included)
    response = client.post("/", data={"title": "<Emma>", "year": "1815"})
    assert response.text == "<p>&lt;Emma&gt; 1816</p>"
    assert client.get("/openapi.json").status_code == 200

    # The same as Parser[Book](await request.form()) in the handler
    response = client.post("/", data={"title": "Emma", "year": "x"})
    assert (response.status_code, response.json()) == (
        400,
        {"detail": "Could not convert 'x' in 'year' to int."},
    )


def test_list_parser_is_filled() -> None:
    data = {"title:id:1": "A", "year:id:1": "1", "title:id:2": "B", "year:id:2": "2"}
    response = create_client(add_rows).post("/", data=data)
    assert response.text == "<p>A 2</p><p>B 3</p>"


def test_other_parameters() -> None:
    def get_user() -> str:
        return "jane"

    async def handler(
        id: int,
        request: Request,
        response: Response,
        data: Parser[Book],
        user: Annotated[str, Depends(get_user)],
        note: Annotated[str, Form()],
        page: int = 1,
    ) -> p:
        response.headers["x-path"] = request.url.path
        return p(t"{id} {data.validate()['title']} {user} {note} {page}")

    client = create_client(handler, "/{id}")
    data = {"title": "Emma", "year": "1", "note": "new"}
    response = client.post("/5?page=2", data=data)
    assert response.text == "<p>5 Emma jane new 2</p>"
    assert response.headers["x-path"] == "/5"
    assert client.get("/openapi.json").status_code == 200


def test_own_dependency_stays() -> None:
    def create() -> Parser[Book]:
        return Parser[Book](FormData([("title", "Own"), ("year", "1")]))

    def annotated(data: Annotated[Parser[Book], Depends(create)]) -> p:
        return show(data.validate())

    def default(data: Parser[Book] = Depends(create)) -> p:  # noqa: B008
        return show(data.validate())

    for handler in (annotated, default):
        response = create_client(handler).post("/", data={"title": "x", "year": "5"})
        assert response.text == "<p>Own 2</p>"


def test_signature_changes_only_with_a_parser() -> None:
    def handler(id: "int", /, *names: str, page: int = 1) -> p:  # noqa: UP037
        return p()

    wrapped: Any = function_wrapper(handler)
    assert "__signature__" not in vars(wrapped)
    assert inspect.signature(wrapped) == inspect.signature(handler)

    signature = inspect.signature(function_wrapper(add))
    assert signature.parameters.keys() == {"data"}
    assert signature.return_annotation is p
    assert inspect.signature(add).parameters["data"].annotation == Parser[Book]


def test_handler_can_be_called_directly() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute
    data = Parser[Book](FormData([("title", "Emma"), ("year", "1")]))
    assert app.post("/")(add)(data).to_html() == "<p>Emma 2</p>"


def test_files_are_open_in_the_handler_and_closed_later() -> None:
    class Photo(Attrs):
        photo: UploadFile
        others: list[UploadFile]

    files: list[Any] = []
    states: list[bool] = []

    async def handler(data: Parser[Photo]) -> LudicResponse:
        photo = data.validate()
        files.extend([photo["photo"], *photo["others"]])
        text = (await photo["photo"].read()).decode()
        task = BackgroundTask(lambda: states.append(files[0].file.closed))
        return LudicResponse(p(text, len(photo["others"])), background=task)

    sent = [("photo", ("a", b"sea")), ("others", ("b", b"1")), ("others", ("c", b"2"))]
    assert create_client(handler).post("/", files=sent).text == "<p>sea2</p>"
    assert states == [False]
    assert [file.file.closed for file in files] == [True, True, True]


def test_file_of_fastapi_next_to_a_parser() -> None:
    async def handler(
        data: Parser[Book], photo: Annotated[UploadFile, File()]
    ) -> p | tuple[p, int]:
        try:
            book = data.validate()
        except ValidationError as error:
            return p(*error.errors.values()), 422
        return p(book["title"], " ", (await photo.read()).decode())

    client = create_client(handler)
    files = {"photo": ("a.txt", b"sea")}
    data = {"title": "Emma", "year": "1"}
    assert client.post("/", data=data, files=files).text == "<p>Emma sea</p>"
    response = client.post("/", data=data | {"year": "x"}, files=files)
    assert response.status_code == 422
    assert response.text == "<p>Enter a whole number.</p>"


class JSResponse(Response):
    media_type = "text/javascript"


def greet(data: Parser[Book]) -> Template:
    return t"greet({data.validate()['title']}, '{data.validate()['title']}')"


def greet_with_header(data: Parser[Book]) -> tuple[Template, dict[str, str]]:
    return greet(data), {"Content-Type": "text/javascript"}


def greet_with_response(data: Parser[Book], response: Response) -> Template:
    response.headers["Content-Type"] = "text/javascript"
    return greet(data)


async def greet_async(response: Response, data: Parser[Book]) -> Any:
    return greet_with_response(data, response)


@pytest.mark.parametrize("is_nested", [False, True])
@pytest.mark.parametrize(
    ("handler", "options"),
    [
        (greet, {"response_class": JSResponse}),
        (greet_with_header, {}),
        (greet_with_response, {}),
        (greet_async, {}),
        (decorate(greet_with_response), {}),
    ],
)
def test_values_of_a_form_in_javascript(
    handler: Callable[..., Any], options: dict[str, Any], is_nested: bool
) -> None:
    app, router = FastAPI(), APIRouter(route_class=LudicRoute)
    router.post("/", **options)(handler)
    if is_nested:
        outer = APIRouter(route_class=LudicRoute)
        outer.include_router(router)
        router = outer
    app.include_router(router, prefix="/greet")

    form = {"title": "'<", "year": "1"}
    response = TestClient(app).post("/greet/", data=form)
    assert response.headers["content-type"].startswith("text/javascript")
    assert response.text == "greet(\"\\u0027\\u003c\", '\\u0027\\u003c')"
