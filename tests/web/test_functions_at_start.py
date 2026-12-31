"""A function that can never work is an error when the route is added.

And nothing else is: an application that works must always start.
"""

import json
from collections.abc import Callable, Iterator
from functools import wraps
from typing import TYPE_CHECKING, Annotated, Any, TypedDict, override

import pytest
from fastapi import APIRouter, FastAPI
from starlette.applications import Starlette
from starlette.datastructures import FormData
from starlette.requests import Request as StarletteRequest
from starlette.responses import Response
from starlette.testclient import TestClient

from ludic.annotations import FunctionError
from ludic.attrs import Attrs, NoAttrs
from ludic.contrib.fastapi import LudicRoute, add_ludic
from ludic.html import p
from ludic.web import Endpoint, LudicApp
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.function_checks import get_form_fields
from ludic.web.parsers import ListParser, Parser
from ludic.web.routing import Mount, Route

if TYPE_CHECKING:
    type Session = Any

create_spec: Any = TypedDict


def parse(**fields: Any) -> Any:
    """Get the parser of a class with these fields."""
    spec: Any = create_spec("Spec", fields)
    return Parser[spec]


def double(value: int) -> int:
    return value * 2


def length(value: str) -> int:
    return len(value)


async def wait(value: str) -> str:
    return value


class Row(Attrs):
    price: Annotated[int, double]


class Order(Attrs):
    rows: Annotated[list[Row], json.loads]


class Name(Attrs):
    name: Annotated[str, length]


class Right(Attrs):
    amount: Annotated[int, double]


class NameParser(Parser[Name]):
    pass


NOT_RUN = r"json\.loads does not say .*'price' of .*Row does not run for it"
RETURNS = r"^length\(\) returns int, and the field 'x' is str\. Write x: Annot"
RETURNS_NAME = r"^length\(\) returns int, and the field 'name' is str"
WAITS = r"<function wait at .* is asynchronous, so no form can wait for it"


def create_handler(annotation: Any, *default: Any) -> Any:
    def save(x: Any) -> p:
        return p(repr(x.validate() if hasattr(x, "validate") else x))

    save.__annotations__["x"] = annotation
    save.__defaults__ = default
    return save


def add_to_app(handler: Any, path: str) -> Any:
    app = LudicApp()
    app.get(path)(handler)
    app.post(path)(handler)
    return app


def add_route(handler: Any, path: str) -> Any:
    app = LudicApp()
    app.add_route(path, handler, methods=["GET", "POST"])
    return app


def add_to_starlette(handler: Any, path: str) -> Any:
    return Starlette(routes=[Route(path, handler, methods=["GET", "POST"])])


def add_method(handler: Any, path: str) -> Any:
    class Rows(Endpoint[NoAttrs]):
        get = post = staticmethod(handler)

        @override
        def render(self) -> p:
            return p()

    app = LudicApp()
    app.endpoint(path)(Rows)
    return app


def add_http_method(handler: Any, path: str) -> Any:
    class Rows(HTTPEndpoint):
        get = post = staticmethod(handler)

    return LudicApp(routes=[Route(path, Rows)])


def add_to_fastapi(handler: Any, path: str) -> Any:
    app = FastAPI()
    add_ludic(app)
    app.post(path)(handler)
    return app


def add_to_router(handler: Any, path: str) -> Any:
    router = APIRouter(route_class=LudicRoute)
    router.add_api_route(path, handler, methods=["POST"])
    app = FastAPI()
    app.include_router(router)
    return app


LUDIC: Any = [add_to_app, add_route, add_to_starlette, add_method, add_http_method]
ALL: Any = [*LUDIC, add_to_fastapi, add_to_router]


@pytest.mark.parametrize("add", ALL)
@pytest.mark.parametrize(
    ("annotation", "message"),
    [
        (Parser[Order], NOT_RUN),
        (ListParser[Order], NOT_RUN),
        (Parser[Name], RETURNS_NAME),
        (NameParser, RETURNS_NAME),
        (parse(x=Annotated[str, wait]), WAITS),
    ],
)
def test_form_that_can_never_be_read(
    add: Callable[..., Any], annotation: Any, message: str
) -> None:
    handler = create_handler(annotation)
    with pytest.raises(FunctionError, match=message) as error:
        add(handler, "/")
    # The same text as without a route, for example in Django
    with pytest.raises(FunctionError) as other:
        annotation(FormData([("rows:_index:0", "[]")])).validate()
    assert str(error.value) == str(other.value)
    assert error.value.__notes__ == [f"It is for 'x' of {__name__}.{get_name(handler)}"]


def get_name(handler: Any) -> str:
    return f"{handler.__qualname__}()"


@pytest.mark.parametrize("add", LUDIC)
def test_value_of_the_query_that_can_never_be_read(add: Callable[..., Any]) -> None:
    for annotation, message in (
        (Annotated[str, length], RETURNS),
        (Annotated[str, length] | None, RETURNS),
        (Annotated[str, wait], WAITS),
        (list[Annotated[str, length]], r"the field 'x' is list\[str\]"),
        (Annotated[list[Annotated[int, double]], sorted], "sorted does not say"),
    ):
        for default in ((), ("",)):
            with pytest.raises(FunctionError, match=message) as error:
                add(create_handler(annotation, *default), "/")
            assert "It is for 'x' of " in error.value.__notes__[0]


@pytest.mark.parametrize("add", LUDIC)
def test_value_of_the_path_that_can_never_be_read(add: Callable[..., Any]) -> None:
    for path in ("/{x}", "/{x:int}", "/{x:path}"):
        with pytest.raises(FunctionError, match=WAITS):
            add(create_handler(Annotated[str, wait]), path)


def test_method_in_the_note() -> None:
    class Rows(HTTPEndpoint):
        def get(self) -> p:
            return p()

        def post(self, data: Parser[Name]) -> p:
            return p()

    with pytest.raises(FunctionError) as error:
        Route("/", Rows)
    (note,) = error.value.__notes__
    assert note.startswith("It is for 'data' of ")
    assert note.endswith("Rows.post()")


# What works today


@pytest.mark.parametrize("add", LUDIC)
def test_path_counts_only_real_values(add: Callable[..., Any]) -> None:
    """Nobody reads the types in the path, so a wrong one works there."""

    def lie(value: str) -> int:
        text: Any = value.upper()
        return text  # type: ignore[no-any-return]

    app = add(create_handler(Annotated[str, lie]), "/{x}")
    assert TestClient(app).get("/a").text == "<p>'A'</p>"
    app = add(create_handler(Annotated[list[Row], json.loads]), "/{x}")
    assert TestClient(app).get("/[]").text == "<p>[]</p>"


def test_method_that_the_route_does_not_have() -> None:
    class Rows(Endpoint[NoAttrs]):
        @classmethod
        def get(cls) -> p:
            return p("ok")

        @classmethod
        def post(cls, data: Parser[Name]) -> p:
            return p()

        @override
        def render(self) -> p:
            return p()

    app = LudicApp(routes=[Route("/", Rows, methods=["GET"])])
    assert TestClient(app).get("/").text == "<p>ok</p>"
    with pytest.raises(FunctionError):
        Route("/", Rows, methods=["POST"])
    with pytest.raises(FunctionError):
        Route("/", Rows)


def test_classes_that_do_it_in_their_own_way() -> None:
    class Own(Parser[Name]):
        @override
        def validate(self) -> Name:
            return {"name": str(self.form_data["name"])}

    class OtherSpec(Parser[Name]):
        def __init__(self, data: Any) -> None:
            super().__init__(data, create_spec("Plain", {"name": str}))

    class Rows(HTTPEndpoint):
        @override
        async def dispatch(self) -> None:
            await Response("own")(self.scope, self.receive, self.send)

        def post(self, data: Parser[Name]) -> p:
            return p()

    for add in ALL:
        for parser in (Own, OtherSpec):
            client = TestClient(add(create_handler(parser), "/"))
            response = client.post("/", data={"name": "Ann"})
            assert "Ann" in response.text
    client = TestClient(LudicApp(routes=[Route("/", Rows)]))
    assert client.post("/", data={"name": "Ann"}).text == "own"


def test_no_method_of_an_endpoint_runs_at_the_start() -> None:
    class Rows(HTTPEndpoint):
        def __init__(self, *args: Any) -> None:
            assert args, "Only a request creates it"
            super().__init__(*args)

        def post(self, data: Parser[Right], size: int = 1) -> p:
            return p(t"{data.validate()['amount']} {size}")

    client = TestClient(LudicApp(routes=[Route("/", Rows)]))
    assert client.post("/?size=3", data={"amount": "2"}).text == "<p>4 3</p>"


def test_what_ludic_does_not_fill() -> None:
    class Other:
        async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
            await Response("other")(scope, receive, send)

    assert TestClient(LudicApp(routes=[Route("/", Other())])).get("/").text == "other"

    # FastAPI reads them by itself
    app = add_to_fastapi(create_handler(Annotated[str, length]), "/")
    assert TestClient(app).post("/?x=a").text == "<p>'a'</p>"
    app = add_to_fastapi(create_handler(Annotated[str, wait]), "/{x}")
    assert TestClient(app).post("/a").text == "<p>'a'</p>"


# Names that are not known at the start


def send(app: Any, **data: str) -> str:
    text: str = TestClient(app).post("/", data=data).text
    return text


def test_class_below_the_handler() -> None:
    app = LudicApp()

    @app.post("/")
    def save(data: Parser[Below]) -> p:
        return p(repr(data.validate()))

    class Below(Attrs):
        name: Annotated[str, length]

    with pytest.raises(FunctionError, match=RETURNS_NAME):
        send(app, name="a")


def test_names_below_the_class() -> None:
    """A guess at the start must not stay for the first request."""

    class Item(Attrs):
        amount: Annotated[int, add_one]

    class Box(Attrs):
        inner: Annotated[Inner, json.loads]

    def add_one(value: Number) -> Number:
        return value + 1

    def read_rows(text: str) -> Rows:
        return json.loads(text)  # type: ignore[no-any-return]

    class Lines(Attrs):
        rows: Annotated[list[Row], read_rows]

    def save_item(data: Parser[Item]) -> p:
        return p(repr(data.validate()["amount"]))

    def save_box(data: Parser[Box]) -> p:
        return p(repr(data.validate()))

    def save_lines(data: Parser[Lines]) -> p:
        return p(repr(data.validate()))

    def show(x: Annotated[int, add_one] = 0) -> p:
        return p(repr(x))

    handlers: list[Any] = [save_item, save_box, save_lines, show]
    apps = [add_to_app(handler, "/") for handler in handlers]

    type Number = int
    type Rows = list[Any]

    class Inner(Attrs):
        price: Annotated[int, double]

    item, box, lines, query = apps
    assert send(item, amount="2") == "<p>3</p>"
    assert TestClient(query).post("/?x=2").text == "<p>3</p>"
    with pytest.raises(FunctionError, match="json.loads does not say"):
        send(box, inner="{}")
    with pytest.raises(FunctionError, match="read_rows does not say"):
        send(lines, rows="[]")


@pytest.mark.parametrize("add", ALL)
def test_names_that_only_type_checkers_know(add: Callable[..., Any]) -> None:
    def check(value: int, session: Session | None = None) -> int:
        return value + 1

    def check_any(value: Session) -> Session:
        return value

    @wraps(check)
    def wrapped(*args: Any) -> int:
        return check(*args)

    parser = parse(
        a=Annotated[int, check], b=Annotated[str, check_any], c=Annotated[int, wrapped]
    )
    app = add(create_handler(parser), "/")
    assert send(app, a="1", b="b", c="1") == "<p>{'a': 2, 'b': 'b', 'c': 2}</p>"


def test_text_as_the_annotation() -> None:
    app = LudicApp()

    @app.post("/")
    def save(data: "Parser[Late]", other: "Late | None" = None) -> "p":  # noqa: UP037
        return p(repr(data.validate()))

    with pytest.raises(NameError):  # Only a class of the module is found by a text
        send(app, name="a")

    with pytest.raises(FunctionError, match=RETURNS_NAME):

        @app.post("/known")
        def known(data: "Parser[Name]") -> "p":  # noqa: UP037
            return p()


if TYPE_CHECKING:
    Late = Name


def test_parameter_in_the_path_of_a_mount() -> None:
    """The route does not know the path around it."""
    route = Route("/", create_handler(Annotated[int, double]))
    app = LudicApp(routes=[Mount("/{x}", routes=[route])])
    assert TestClient(app).get("/2/").text == "<p>4</p>"


# The work is done once


@pytest.fixture
def count_reads() -> Iterator[Callable[[], int]]:
    get_form_fields.cache_clear()
    yield lambda: get_form_fields.cache_info().misses
    get_form_fields.cache_clear()


def test_first_request_reads_nothing_again(count_reads: Callable[[], int]) -> None:
    app = LudicApp()
    for number in range(300):
        app.post(f"/{number}")(create_handler(parse(x=Annotated[int, double])))
    app.post("/query")(create_handler(Annotated[int, double], 0))
    assert count_reads() == 301
    client = TestClient(app)
    for number in range(300):
        assert client.post(f"/{number}", data={"x": "1"}).status_code == 200
    assert client.post("/query?x=2").text == "<p>4</p>"
    assert count_reads() == 301


def test_request_of_starlette_is_filled() -> None:
    def show(request: StarletteRequest, x: Annotated[int, double] = 1) -> p:
        return p(t"{request.method} {x}")

    client = TestClient(add_to_app(show, "/"))
    assert client.get("/?x=2").text == "<p>GET 4</p>"
