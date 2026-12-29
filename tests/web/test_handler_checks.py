import functools
import warnings
from collections.abc import Callable, Iterator
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, override
from uuid import UUID

import pytest
from starlette.endpoints import HTTPEndpoint as StarletteEndpoint
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.base import BaseElement
from ludic.checks import (
    LudicWarning,
    PathParameterWarning,
    PathValueWarning,
    UnfilledParameterWarning,
    check_attributes,
)
from ludic.html import p
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.datastructures import QueryParams
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.handler_checks import check_query
from ludic.web.routing import Mount, Route

app = LudicApp()


@app.get("/number")
def number(page: int = 1) -> p:
    return p(str(page))


@app.get("/text")
def text(page: str | None = "1") -> p:
    return p(str(page))


@app.get("/request")
def with_request(request: Request, params: QueryParams, size: int = 10) -> p:
    return p(params.get("page", ""), str(size))


@app.get("/path/{page:int}")
def path(page: int) -> p:
    return p(str(page))


@app.get("/rest")
def rest(*args: str, **page: str) -> p:
    return p("rest")


@app.endpoint("/endpoint")
class Item(Endpoint[NoAttrs]):
    @classmethod
    def get(cls, page: int = 1) -> p:
        return p(str(page))

    @override
    def render(self) -> p:
        return p()


client = TestClient(app)


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def test_parameter_that_is_not_filled() -> None:
    with pytest.warns(LudicWarning) as caught:
        assert client.get("/number?page=2").text == "<p>1</p>"
    (item,) = [item for item in caught if item.category is UnfilledParameterWarning]
    assert str(item.message) == (
        "number() does not get 'page' from the query of the URL, so it has its default "
        "value. Write page: str | None = None and convert the text."
    )
    assert item.filename == __file__
    assert item.lineno == number.__code__.co_firstlineno


def test_type_that_a_text_cannot_be() -> None:
    def show(page: list[str] | None = None, *, other: Request | None) -> p:
        return p(repr((page, other)))

    app = LudicApp()
    app.get("/")(show)
    with pytest.warns(UnfilledParameterWarning) as caught:
        assert TestClient(app).get("/?page=2&other=3").text == "<p>(None, None)</p>"
    messages = [str(item.message) for item in caught]
    assert messages[0] == (
        "show() does not get 'page' from the query of the URL, because a text cannot "
        "be list[str] | None. If it should come from there, read it from params: "
        "QueryParams."
    )
    assert messages[1].startswith("show() does not get 'other' from the query")
    assert len(messages) == 2


def test_method_of_an_endpoint() -> None:
    with pytest.warns(UnfilledParameterWarning, match=r"^get\(\) .* 'page'"):
        client.get("/endpoint?page=2")


@pytest.mark.parametrize(
    "url",
    [
        "/number",
        "/number?other=2",
        "/text?page=2",
        "/request?page=2",
        "/path/3?page=2",
        "/rest?args=1&page=2",
    ],
)
def test_no_false_alarm(url: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert client.get(url).status_code == 200


def test_handler_that_is_not_a_function() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        check_query(functools.partial(number), {}, {"page": "2"})


def test_nothing_when_the_checks_are_off() -> None:
    check_attributes(False)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert client.get("/number?page=2").text == "<p>1</p>"


def create_handler(annotation: Any) -> Any:
    def show(id: Any) -> p:
        return p(repr(id))

    show.__annotations__["id"] = annotation
    return show


@pytest.mark.parametrize(
    ("annotation", "advice"),
    [
        (int, "not as int. Write {id:int} in the path."),
        (int | None, "not as int. Write {id:int} in the path."),
        (Annotated[int, "The number"], "not as int. Write {id:int} in the path."),
        (float, "not as float. Write {id:float} in the path."),
        (UUID, "not as UUID. Write {id:uuid} in the path."),
        (bool, "not as bool. Write id: str and convert it."),
        (date, "not as date. Write id: str and convert it."),
        (Decimal, "not as Decimal. Write id: str and convert it."),
    ],
)
def test_text_in_the_path(annotation: Any, advice: str) -> None:
    app = LudicApp()
    handler = create_handler(annotation)
    with pytest.warns(PathParameterWarning) as caught:
        app.get("/items/{id}")(handler)
    (item,) = caught
    assert str(item.message) == (
        f"show() gets 'id' from the path '/items/{{id}}' as a text, {advice}"
    )
    assert (item.filename, item.lineno) == (__file__, handler.__code__.co_firstlineno)
    assert TestClient(app).get("/items/5").text == "<p>'5'</p>"


def test_text_in_the_path_with_other_parameters() -> None:
    app = LudicApp()
    with pytest.warns(PathParameterWarning, match=r"Write \{id:int\} in the path"):
        app.get("/x/{other}/{id}")(create_handler(int))
    assert TestClient(app).get("/x/a/5").text == "<p>'5'</p>"


def test_text_in_the_path_of_an_endpoint() -> None:
    class Room(Endpoint[NoAttrs]):
        @classmethod
        def get(cls, id: str) -> p:
            return p(id)

        @classmethod
        def put(cls, id: int) -> p:
            return p(str(id))

        @override
        def render(self) -> p:
            return p()

    class Plain(HTTPEndpoint):
        def get(self, path: int) -> p:
            return p(str(path))

    with pytest.warns(PathParameterWarning, match=r"^put\(\) gets 'id'") as caught:
        LudicApp().endpoint("/rooms/{id}")(Room)
    assert len(caught) == 1
    with pytest.warns(PathParameterWarning, match=r"^get\(\) gets 'path'"):
        LudicApp().add_route("/files/{path:path}", Plain)


def test_no_false_alarm_about_the_path() -> None:
    app = LudicApp()

    def converts(handler: Callable[..., p]) -> Callable[..., p]:
        @functools.wraps(handler)
        def wrapper(id: str) -> p:
            return handler(id=int(id))

        return wrapper

    @converts
    def converted(id: int) -> p:
        return p(repr(id))

    def later(id: int, other: Any) -> p:
        return p()

    later.__annotations__["other"] = "DefinedLater"

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        app.get("/converted/{id}")(converted)
        for annotation in (str, str | None, int | str, Any, object, list[int], "str"):
            app.get("/items/{id}")(create_handler(annotation))
        for path in ("/x/{id:int}", "/x", "/x/{other}", "/x/{id:int}/{other}"):
            app.get(path)(create_handler(int))
        app.get("/x/{id:uuid}")(create_handler(UUID))
        app.get("/later/{id}")(later)
        app.add_route("/partial/{id}", functools.partial(create_handler(int)))
        app.add_route("/asgi/{id}", StarletteEndpoint)
    assert TestClient(app).get("/converted/5").text == "<p>5</p>"


def test_nothing_about_the_path_when_the_checks_are_off() -> None:
    check_attributes(False)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        LudicApp().get("/items/{id}")(create_handler(int))


static = LudicApp()
static.mount("/static", LudicApp(), name="static")


def test_query_in_a_parameter_of_a_path() -> None:
    with pytest.warns(PathValueWarning) as caught:
        url = static.url_path_for("static", path="style.css?v=3")
    assert url == "/static/style.css%3Fv=3"
    (item,) = caught
    assert str(item.message) == (
        "The address has path='style.css?v=3', where the '?' is quoted, because it is "
        "a part of the path. If '?v=3' is a query, add it after the address: "
        "f\"{request.url_path_for(..., path='style.css')}?v=3\"."
    )
    assert issubclass(item.category, LudicWarning)
    assert item.filename == __file__


def test_query_in_a_parameter_of_a_request() -> None:
    """Also the methods of an endpoint warn at the line that calls them."""

    class Links(Endpoint[NoAttrs]):
        @classmethod
        def get(cls) -> Links:
            return cls()

        @override
        def render(self) -> p:
            assert self.request
            url = self.request.url_path_for("static", path="a.css?v=3")
            return p(url, self.url_for("static", path="b.css?v=3").path)

    app = LudicApp(routes=[Mount("/static", app=LudicApp(), name="static")])
    app.add_route("/", Links)
    with pytest.warns(PathValueWarning) as caught:
        TestClient(app).get("/")
    assert [item.filename for item in caught] == [__file__, __file__]


def test_none_in_a_path() -> None:
    app = LudicApp(routes=[Route("/users/{id}", create_handler(Any), name="user")])
    with pytest.warns(PathValueWarning) as caught:
        assert app.url_path_for("user", id=None) == "/users/None"
    (item,) = caught
    assert str(item.message) == (
        "The address has id=None, so its path has the text 'None'. Is it an object "
        "that is not saved yet?"
    )
    assert item.filename == __file__


def test_no_false_alarm_about_a_query_in_a_path() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for value in ("Who?", "a=b", "What? a = b", "?", "a?b", "a.css"):
            static.url_path_for("static", path=value)
        static.url_path_for("static", path=date(2026, 1, 1).isoformat())


def test_nothing_about_a_query_when_the_checks_are_off() -> None:
    check_attributes(False)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        static.url_path_for("static", path="style.css?v=3")
