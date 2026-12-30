"""Handlers that are written as in FastAPI. The advice in the messages has to work."""

import functools
import inspect
import re
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Annotated, Any, TypedDict, override

import pytest
from fastapi import FastAPI
from pydantic import BaseModel
from starlette.testclient import TestClient

from ludic.attrs import Attrs, NoAttrs
from ludic.base import BaseElement
from ludic.checks import UnfilledParameterWarning, check_attributes
from ludic.contrib.fastapi import add_ludic
from ludic.html import p
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.parsers import ListParser, Parser

FORM: dict[str, Any] = {"data": {"amount": "2"}}
JSON: dict[str, Any] = {"json": {"amount": 2}}


class Typed(TypedDict):
    amount: int


class Order(Attrs):
    amount: int


@dataclass
class Record:
    amount: int


class Model(BaseModel):
    amount: int


class User:
    name = "Ann"


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def create_handler(annotation: Any, name: str = "order") -> Any:
    source = f"def create({name}):\n    return p(str({name}))"
    scope: dict[str, Any] = {"p": p, "__name__": __name__}
    exec(source, scope)  # noqa: S102
    scope["create"].__annotations__[name] = annotation
    return scope["create"]


def send(handler: Any, content: dict[str, Any], url: str = "/") -> tuple[int, str]:
    app = LudicApp()
    app.post("/")(handler)
    response = TestClient(app).post(url, **content)
    return response.status_code, response.text


def get_error(handler: Any) -> str:
    with pytest.raises(TypeError) as caught:
        send(handler, FORM)
    return str(caught.value)


def get_warning(
    handler: Any, content: dict[str, Any], answer: str = "amount: Enter a whole number."
) -> str:
    """Get the only warning. The visitor gets the same answer without the checks."""
    with pytest.warns(UnfilledParameterWarning) as caught:
        assert send(handler, content) == (400, answer)
    (item,) = caught
    check_attributes(False)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert send(handler, content) == (400, answer)
    check_attributes()
    return str(item.message)


def follow_advice(message: str) -> None:
    """Write the handler from the code in the message, and send what it is for."""
    scope: dict[str, Any] = {"Attrs": Attrs, "Parser": Parser, "Request": Request}
    scope |= {"p": p, "__name__": __name__}
    if found := re.search(r"async def create\(.*?\)", message):
        (value,) = re.findall(r"await request\.json\(\)", message)
        content, head = JSON, found[0]
    else:
        (class_,) = re.findall(r"class \w+\(Attrs\)", message)
        (parameter,) = re.findall(r"\w+: Parser\[\w+\]", message)
        (value,) = re.findall(r"\w+\.validate\(\)", message)
        exec(f"{class_}:\n    amount: int", scope)  # noqa: S102
        content, head = FORM, f"def create({parameter})"
    source = f"{head}:\n    x = {value}\n    return p(str(x['amount'] + 1))"
    exec(source, scope)  # noqa: S102
    assert send(scope["create"], content) == (200, "<p>3</p>")


@pytest.mark.parametrize(
    ("annotation", "name"),
    [
        (Typed, "Typed"),
        (Order, "Order"),
        (Annotated[Order, "note"], "Order"),
        (Record, "Record"),
        (Model, "Model"),
    ],
)
def test_class_as_in_fastapi(annotation: Any, name: str) -> None:
    message = get_error(create_handler(annotation))
    assert message == (
        "create() needs 'order', and Ludic does not fill a class from the request. For "
        f"a form, write class {name}(Attrs), order: Parser[{name}] and "
        "order.validate()."
    )
    follow_advice(message)


@pytest.mark.parametrize("annotation", [User, bytes, dict[str, Any], Any, list[Order]])
def test_what_no_parser_reads(annotation: Any) -> None:
    assert get_error(create_handler(annotation)) == (
        "create() needs 'order', and Ludic does not fill it. Write request: Request "
        "and get it in the handler."
    )


def test_every_missing_parameter_is_named_once() -> None:
    def create(order: Order, request: Request, user: User, *, _page: int) -> p:
        return p()

    message = get_error(create)
    assert re.findall(r"create\(\) needs '(\w+)'", message) == ["order", "user"]

    def untyped(request, *, _page: int, size: int = 1) -> p:  # type: ignore[no-untyped-def]
        return p()

    assert get_error(untyped).startswith("untyped() needs 'request', and Ludic")


def with_user(handler: Callable[..., p]) -> Callable[..., p]:
    @functools.wraps(handler)
    def wrapper(**kwargs: Any) -> p:
        return handler(**kwargs, user=User())

    return wrapper


def test_decorator_that_gives_a_parameter() -> None:
    @with_user
    def show(user: User) -> p:
        return p(user.name)

    @with_user
    def create(user: User, order: Order) -> p:
        return p(user.name)

    assert send(show, FORM) == (200, "<p>Ann</p>")
    message = get_error(create)
    assert message.startswith("create() needs 'order', and")
    assert "'user'" not in message


def test_decorator_that_hides_a_parameter() -> None:
    def create(user: User) -> p:
        return p()

    @functools.wraps(create)
    def wrapper(**kwargs: Any) -> p:
        return create(**kwargs)

    wrapper.__signature__ = inspect.Signature()  # type: ignore[attr-defined]  # ty: ignore[missing-attribute]
    assert get_error(wrapper).startswith("create() needs 'user', and Ludic does not")


def test_methods_of_endpoints() -> None:
    class Orders(Endpoint[NoAttrs]):
        @classmethod
        def post(cls, order: Order) -> p:
            return p()

        @classmethod
        def put(cls, amount: int) -> p:
            return p()

        @override
        def render(self) -> p:
            return p()

    class Others(HTTPEndpoint):
        def post(self, order: Order) -> p:
            return p()

        def put(self, amount: int) -> p:
            return p()

    for endpoint in (Orders, Others):
        app = LudicApp()
        app.add_route("/", endpoint)
        client = TestClient(app)
        with pytest.raises(TypeError, match=r"^post\(\) needs 'order', .*Parser\[Ord"):
            client.post("/", data={"amount": "2"})
        with pytest.warns(UnfilledParameterWarning, match=r"^put\(\) reads 'amount'"):
            assert client.put("/", data={"amount": "2"}).status_code == 400


def test_other_errors_of_a_handler_stay() -> None:
    def load(order: Order) -> p:
        return p()

    def create() -> p:
        return load()  # type: ignore[call-arg]  # ty: ignore[missing-argument]

    assert "load() missing 1 required positional argument" in get_error(create)


def test_handler_of_exceptions() -> None:
    """Nothing fills a ``Parser`` there, so the advice would not be true."""

    def show(request: Request, exc: Exception, order: Order, user: User, x: User) -> p:
        return p()

    app = LudicApp()
    app.add_exception_handler(404, show)
    with pytest.raises(TypeError, match=r"show\(\) missing 1 required positional"):
        TestClient(app).get("/")


def check_amount(value: int) -> int:
    return value


@pytest.mark.parametrize("annotation", [int, Annotated[int, check_amount]])
def test_value_of_a_form_as_in_fastapi(annotation: Any) -> None:
    handler = create_handler(annotation, "amount")
    start = "create() reads 'amount' from the path or the query and not from the body. "
    message = get_warning(handler, FORM)
    assert message == start + (
        "For a form, move 'amount' to class Data(Attrs), and write data: Parser[Data] "
        "and data.validate()."
    )
    follow_advice(message)
    message = get_warning(handler, JSON)
    assert message == start + (
        "For JSON, write async def create(request: Request) and await request.json()."
    )
    follow_advice(message)
    get_warning(handler, {"data": {"amount": "2"}, "files": {"file": b"x"}})
    parts = {"content": iter([b"{}"]), "headers": {"Content-Type": "application/json"}}
    with pytest.warns(UnfilledParameterWarning, match="For JSON"):  # No length is sent
        assert send(handler, parts)[0] == 400


def test_parser_and_json() -> None:
    def create(order: Parser[Order]) -> p:
        return p(str(order.validate()))

    message = get_warning(create, JSON)
    assert message == (
        "create() gets an empty form, because Parser does not read JSON. In htmx, "
        "leave out the extension json-enc. In fetch, send body: new FormData(form) "
        "without a Content-Type. For JSON, write async def create(request: Request) "
        "and await request.json()."
    )
    follow_advice(message)
    content = {
        "content": '{"amount": 2}',
        "headers": {"Content-Type": "application/problem+json; charset=utf-8"},
    }
    assert get_warning(create, content) == message


def test_list_parser_and_json() -> None:
    def create(rows: ListParser[Order]) -> p:
        return p(str(len(rows.validate())))

    with pytest.warns(UnfilledParameterWarning, match="gets an empty form"):
        assert send(create, JSON) == (200, "<p>0</p>")


def test_no_false_alarm() -> None:
    def create(amount: int) -> p:
        return p(str(amount))

    def parse(order: Parser[Order]) -> p:
        return p(str(order.validate()["amount"]))

    async def read(request: Request) -> p:
        return p(str((await request.json())["amount"]))

    app = LudicApp()
    app.get("/")(create)
    app.get("/form")(parse)
    empty = {"headers": {"Content-Type": "application/x-www-form-urlencoded"}}
    message = "amount: Enter a whole number."
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert send(create, FORM, "/?amount=3") == (200, "<p>3</p>")
        assert send(create, FORM, "/?amount=x") == (400, message)
        assert send(create, {}) == (400, message)
        assert send(create, empty) == (400, message)
        assert send(create, {"content": "amount=2"}) == (400, message)
        assert send(parse, FORM) == (200, "<p>2</p>")
        assert send(parse, {}) == (400, message)
        assert send(read, JSON) == (200, "<p>2</p>")
        # Some programs send this header with every request
        headers = {"Content-Type": "application/json"}
        client = TestClient(app, headers=headers)
        assert client.get("/").status_code == 400
        assert client.get("/form?amount=2").text == "<p>2</p>"
        app.delete("/")(create)
        assert client.delete("/").status_code == 400


def test_fastapi_answers_itself() -> None:
    app = FastAPI()
    add_ludic(app)

    @app.post("/model")
    def create(order: Model) -> p:
        return p(str(order.amount))

    @app.post("/number")
    def number(amount: int) -> p:
        return p(str(amount))

    @app.post("/form")
    def form(order: Parser[Order]) -> p:
        return p(str(order.validate()["amount"]))

    client = TestClient(app)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert client.post("/model", json={"amount": 2}).text == "<p>2</p>"
        assert client.post("/model", data={"amount": "2"}).status_code == 422
        assert client.post("/number", data={"amount": "2"}).status_code == 422
        assert client.post("/form", data={"amount": "2"}).text == "<p>2</p>"
        assert client.post("/form", json={"amount": 2}).status_code == 400
