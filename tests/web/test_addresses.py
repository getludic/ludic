"""The address of a handler has to lead to that handler."""

import functools
from collections.abc import Callable
from typing import Any, override

import pytest
from starlette.applications import Starlette
from starlette.convertors import Convertor
from starlette.datastructures import URLPath
from starlette.requests import Request as StarletteRequest
from starlette.responses import PlainTextResponse
from starlette.routing import BaseRoute, NoMatchFound
from starlette.routing import Mount as StarletteMount
from starlette.routing import Route as StarletteRoute
from starlette.testclient import TestClient
from starlette.websockets import WebSocket

from ludic.attrs import Attrs, NoAttrs
from ludic.catalog.loaders import LazyLoader
from ludic.html import div, p
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.addresses import HandlerAddressError
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.routing import Host, Mount, Route

type Handler = Callable[..., Any]


def create_handler(text: str, name: str = "index") -> Handler:
    """Create a function as if it was in another module."""

    def handler() -> p:
        return p(text)

    handler.__name__ = name
    return handler


def create_endpoint(text: str) -> Handler:
    class Index(Endpoint[NoAttrs]):
        @classmethod
        def get(cls) -> p:
            return p(text)

        @override
        def render(self) -> p:
            return p(text)

    return Index


def create_http_endpoint(text: str) -> Handler:
    class Index(HTTPEndpoint):
        def get(self) -> p:
            return p(text)

    return Index


def create_method(text: str) -> Handler:
    class Pages:
        def index(self) -> p:
            return p(text)

    return Pages().index


CREATORS = [create_handler, create_endpoint, create_http_endpoint, create_method]


def add_links(app: Starlette, *handlers: Handler) -> None:
    """Add a page with the addresses of the handlers."""

    def links(request: Request) -> div:
        urls = [request.url_path_for(handler) for handler in handlers]
        root = request.scope.get("app_root_path", "")
        for url, handler in zip(urls, handlers, strict=True):
            assert request.url_for(handler).path == root + url
        return div(" ".join(urls))

    app.router.routes.append(Route("/links", links))


def get_links(app: Any, path: str = "/links") -> list[str]:
    response = TestClient(app).get(path)
    assert response.status_code == 200
    return str(response.text).removeprefix("<div>").removesuffix("</div>").split()


def check(app: Any, path: str = "/links") -> None:
    """Check that the addresses lead to the handlers "first" and "second"."""
    client = TestClient(app)
    texts = [client.get(url).text for url in get_links(app, path)]
    assert texts == ["<p>first</p>", "<p>second</p>"]


@pytest.mark.parametrize("create", CREATORS)
def test_same_names_in_one_app(create: Callable[[str], Handler]) -> None:
    first, second = create("first"), create("second")
    app = LudicApp()
    app.get("/first")(first)
    app.get("/second")(second)
    add_links(app, first, second)
    check(app)
    assert app.url_path_for(second) == "/second"


@pytest.mark.parametrize("create", CREATORS)
@pytest.mark.parametrize("names", [(None, None), ("a", None), ("a", "b"), ("a", "a")])
@pytest.mark.parametrize("mount", [Mount, StarletteMount])
@pytest.mark.parametrize("app_type", [LudicApp, Starlette])
def test_same_names_in_mounted_apps(
    create: Callable[[str], Handler],
    names: tuple[str | None, str | None],
    mount: type[StarletteMount],
    app_type: type[Starlette],
) -> None:
    first, second, outer = create("first"), create("second"), create("outer")
    a, b = LudicApp(), LudicApp()
    a.add_route("/", first)
    b.add_route("/", second)
    routes = [
        Route("/", outer),
        mount("/a", app=a, name=names[0]),
        mount("/b", app=b, name=names[1]),
    ]
    app = app_type(routes=routes)
    for place in (app, a, b):
        add_links(place, first, second, outer)
    for path in ("/links", "/a/links", "/b/links"):
        assert get_links(app, path) == ["/a/", "/b/", "/"]
    client = TestClient(app)
    assert client.get("/b/").text == "<p>second</p>"


def test_mount_of_app_belongs_to_ludic() -> None:
    first, second = create_handler("first"), create_handler("second")
    inner, app = LudicApp(), LudicApp()
    inner.get("/")(second)
    app.get("/")(first)
    app.mount("/a", inner, name="a")
    add_links(inner, first, second)
    assert isinstance(app.routes[-1], Mount)
    check(app, "/a/links")


@pytest.mark.parametrize("names", [("a", "b"), (None, "b"), ("a", None), (None, None)])
def test_nested_mounts(names: tuple[str | None, str | None]) -> None:
    first, second = create_handler("first"), create_handler("second")
    inner, middle, app = LudicApp(), LudicApp(), LudicApp()

    @inner.get("/named")
    def named(request: Request) -> div:
        return div(request.url_path_for("index"))

    inner.get("/")(second)
    middle.mount("/b", inner, name=names[1])
    app.mount("/a", middle, name=names[0])
    app.get("/")(first)
    add_links(inner, first, second)
    check(app, "/a/b/links")
    if any(names):  # A name leads to the first route, like in Starlette
        full_name = ":".join([*filter(None, names), "index"])
        assert app.url_path_for(full_name) == "/a/b/"


def test_name_in_nested_mounts() -> None:
    inner, app = LudicApp(), LudicApp()

    @inner.get("/named")
    def named(request: Request) -> div:
        return div(request.url_path_for("named"))

    routes = [Mount("/b", app=inner, name="b")]
    app.mount("/a", LudicApp(routes=routes), name="a")
    assert get_links(app, "/a/b/named") == ["/a/b/named"]


def detail(id: str) -> p:
    return p(id)


def test_first_path_with_the_parameters_is_used() -> None:
    app = LudicApp()
    for path in ("/new", "/items/{id:int}", "/old/{id}", "/by/{user}"):
        app.get(path)(detail)
    assert app.url_path_for(detail) == "/new"
    assert app.url_path_for(detail, id=1) == "/items/1"
    assert app.url_path_for(detail, user="a") == "/by/a"
    with pytest.raises(HandlerAddressError) as error:
        app.url_path_for(detail, x=1)
    assert str(error.value) == (
        "detail is at /new, so it needs no parameters, or "
        "at /items/{id}, so it needs id, or at /old/{id}, so it needs id, or "
        "at /by/{user}, so it needs user, but got x."
    )


def test_parameters_that_do_not_fit() -> None:
    inner = LudicApp(routes=[Route("/comments/{id:int}", detail)])
    app = LudicApp(routes=[Mount("/posts/{post_id}", app=inner, name="posts")])
    assert app.url_path_for(detail, post_id="a", id=1) == "/posts/a/comments/1"

    message = "detail is at /posts/{post_id}/comments/{id}, so it needs post_id and id"
    with pytest.raises(NoMatchFound) as error:
        app.url_path_for(detail, id=1)
    assert str(error.value) == f"{message}, but got id."
    with pytest.raises(NoMatchFound) as error:
        app.url_path_for(detail)
    assert str(error.value) == f"{message}, but got none."
    with pytest.raises(NoMatchFound) as error:
        app.url_path_for(detail, post_id=1, id=1, x=1)
    assert str(error.value) == f"{message}, but got post_id, id and x."


def test_parameter_with_the_same_name_in_a_mount() -> None:
    app = LudicApp(routes=[Mount("/a/{id}", routes=[Route("/{id}", detail)])])
    with pytest.raises(NoMatchFound, match="so it needs id and id, but got id"):
        app.url_path_for(detail, id=1)


def test_path_as_a_parameter_in_a_mount() -> None:
    def file(path: str) -> p:
        return p(path)

    app = LudicApp(routes=[Mount("/{org}", routes=[Route("/f/{path:path}", file)])])
    assert app.url_path_for(file, org="a", path="b/c") == "/a/f/b/c"


def test_same_app_mounted_twice() -> None:
    index = create_handler("index")
    inner = LudicApp()
    inner.get("/")(index)
    add_links(inner, index)
    app = LudicApp()
    app.mount("/a", inner)
    app.mount("/a/b", inner)
    app.router.routes.reverse()  # The longer path has to be first to be found
    app.mount("/b", inner)
    add_links(app, index)
    assert get_links(app) == ["/a/b/"]
    for path in ("/a", "/b", "/a/b"):
        assert get_links(app, f"{path}/links") == [f"{path}/"]
    client = TestClient(app, root_path="/root")
    assert client.get("/root/b/links").text == "<div>/b/</div>"


def test_app_created_more_than_once() -> None:
    """Attribute ``route`` of the handler belongs to the first one."""
    index = create_handler("index")
    for path in ("/first", "/second"):
        app = LudicApp()
        app.get(path)(index)
        assert app.url_path_for(index) == path


def decorate(function: Handler) -> Handler:
    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return function(*args, **kwargs)

    return wrapper


def test_handler_inside_of_decorators() -> None:
    first, second = create_handler("first"), create_handler("second")
    app = LudicApp()
    app.get("/first")(first)
    app.get("/second")(second)
    decorated = decorate(decorate(second))
    assert app.url_path_for(decorated) == "/second"

    # The decorated function has its own address when it is registered
    app.get("/decorated")(decorated)
    assert app.url_path_for(decorated) == "/decorated"
    assert app.url_path_for(second) == "/second"


@pytest.mark.parametrize("create", [create_handler, create_method])
def test_decorator_only_at_the_registration(create: Callable[[str], Handler]) -> None:
    first, second = create("first"), create("second")
    inner = LudicApp(routes=[Route("/second", decorate(decorate(second)))])
    app = LudicApp(routes=[Route("/first", decorate(first)), Mount("/in", app=inner)])
    add_links(app, first, second)
    check(app)

    # A handler that is registered itself always wins
    app.get("/itself")(second)
    assert app.url_path_for(second) == "/itself"


def test_same_function_in_more_decorators() -> None:
    function = create_handler("function")
    first, second, third = (decorate(function) for _ in range(3))
    app = LudicApp()
    app.get("/first")(first)
    app.get("/second/{id}")(second)
    assert app.url_path_for(second, id=1) == "/second/1"
    assert app.url_path_for(function, id=1) == "/second/1"
    assert app.url_path_for(function) == "/first"
    with pytest.raises(NoMatchFound, match="index from .* is not registered"):
        app.url_path_for(third)


def test_partial_functions_and_other_objects() -> None:
    first, second = functools.partial(detail, "a"), functools.partial(detail, "b")
    app = LudicApp()
    app.get("/first")(first)
    app.get("/second")(second)
    assert app.url_path_for(second) == "/second"


def test_methods_of_two_objects() -> None:
    class Pages:
        def index(self) -> p:
            return p("index")

    first, second, third = Pages(), Pages(), Pages()
    app = LudicApp()
    app.get("/first")(first.index)
    app.get("/second")(second.index)
    assert app.url_path_for(second.index) == "/second"
    with pytest.raises(NoMatchFound):
        app.url_path_for(third.index)


def test_handler_without_a_route() -> None:
    registered, other = create_handler("registered"), create_handler("other")
    app = LudicApp()
    app.get("/")(registered)
    LudicApp().get("/other")(other)  # It has the attribute ``route`` from here
    for handler in (other, create_handler("new"), div):
        with pytest.raises(NoMatchFound, match="is not registered in the app"):
            app.url_path_for(handler)


def test_child_of_a_registered_class() -> None:
    parent = create_endpoint("parent")
    child = type("Child", (parent,), {})  # type: ignore[arg-type]  # ty: ignore[invalid-base]
    app = LudicApp()
    app.add_route("/parent", parent)
    with pytest.raises(NoMatchFound, match="Child from .* is not registered"):
        app.url_path_for(child)
    app.add_route("/child", child)
    assert app.url_path_for(child) == "/child"


def test_plain_routes_of_starlette() -> None:
    def index(request: StarletteRequest) -> PlainTextResponse:
        return PlainTextResponse("index")

    app = LudicApp(routes=[StarletteRoute("/index", index)])
    assert app.url_path_for(index) == "/index"


def test_websockets_and_hosts() -> None:
    async def socket(websocket: WebSocket) -> None:
        pass

    index = create_handler("index")
    app = LudicApp()
    app.router.add_websocket_route("/ws/{id}", socket)
    inner = LudicApp(routes=[Route("/", index)])
    app.router.routes.append(Host("{user}.a.com", app=inner))
    url = app.url_path_for(socket, id=1)
    assert (url, url.protocol) == ("/ws/1", "websocket")
    url = app.url_path_for(index, user="me")
    assert url.make_absolute_url("https://b.com") == "https://me.a.com/"


class Unknown(BaseRoute):
    """A container of routes that Ludic cannot look into."""

    def __init__(self, name: str) -> None:
        self.name = name

    def url_path_for(self, name: str, /, **path_params: Any) -> URLPath:
        if name != self.name or path_params:
            raise NoMatchFound(name, path_params)
        return URLPath("/unknown", "http")


def test_unknown_container_is_asked_for_the_name() -> None:
    first, second = create_handler("first"), create_handler("second")
    app = LudicApp()
    app.get("/first")(first)
    with pytest.raises(NoMatchFound):
        app.url_path_for(second)

    routes = [Unknown("other"), Unknown("index")]
    app.router.routes.append(Mount("/in/{org}", routes=routes))
    assert app.url_path_for(second, org="a") == "/in/a/unknown"
    assert app.url_path_for(first) == "/first"
    with pytest.raises(NoMatchFound):
        app.url_path_for(second)


class ItemAttrs(Attrs, total=False):
    id: str
    name: str


def test_endpoint_fills_parameters_from_its_attributes() -> None:
    """Also when its first route is in another app."""

    class Item(Endpoint[ItemAttrs]):
        @classmethod
        def get(cls, id: str, org: str = "") -> Item:
            return cls(id=id, name="x")

        @override
        def render(self) -> div:
            assert self.request
            org = self.request.path_params.get("org")
            return div(self.url_for(Item, org=org).path)

    class Lazy(Endpoint[ItemAttrs]):
        @classmethod
        def get(cls) -> Lazy:
            return cls(id="2")

        @override
        def render(self) -> LazyLoader:
            return self.lazy_load(Item, org="b")

    LudicApp().add_route("/old/{name}", Item)
    inner = LudicApp()
    inner.add_route("/items/{id}", Item)
    app = LudicApp(routes=[Route("/lazy", Lazy), Mount("/{org}", app=inner)])
    assert 'hx-get="/b/items/2"' in TestClient(app).get("/lazy").text
    assert get_links(app, "/a/items/1") == ["/a/items/1"]
    assert get_links(inner, "/items/1") == ["/items/1"]


@pytest.mark.parametrize(
    ("path", "params", "message"),
    [
        (
            "/tags/{name}",
            {"name": "C/C++"},
            "name='C/C++', which has a slash. "
            "Only {name:path} in the path accepts that.",
        ),
        (
            "/tags/{name}",
            {"name": ""},
            "name='', which is empty. Only {name:path} in the path accepts that.",
        ),
        (
            "/in/{org}/{id:int}/{name}",
            {"org": "x", "id": 1, "name": "a/b"},
            "name='a/b', which has a slash. Only {name:path} in the path accepts that.",
        ),
        (
            "/items/{id:int}",
            {"id": -1},
            "id=-1, which its path does not accept: "
            "Negative integers are not supported.",
        ),
    ],
)
def test_value_that_the_path_does_not_accept(
    path: str, params: dict[str, Any], message: str
) -> None:
    app = LudicApp()
    tag = app.get(path)(create_handler("x", "tag"))
    for endpoint in (tag, "tag"):
        # Starlette raises an ``AssertionError``, which an application can catch.
        for error in (NoMatchFound, AssertionError):
            with pytest.raises(error) as caught:
                app.url_path_for(endpoint, **params)
            assert str(caught.value) == f"The address of tag got {message}"


def test_value_that_the_path_does_not_accept_in_a_request() -> None:
    app = LudicApp()

    @app.get("/tags/{name}")
    def tag(name: str) -> p:
        return p(name)

    @app.get("/")
    def index(request: Request) -> p:
        return p(str(request.url_for(tag, name="a/b")))

    with pytest.raises(HandlerAddressError, match="The address of tag got name='a/b'"):
        TestClient(app).get("/")


def test_error_of_an_own_convertor_stays() -> None:
    class Even(Convertor[int]):
        regex = "[0-9]+"

        @override
        def convert(self, value: str) -> int:
            return int(value)

        @override
        def to_string(self, value: int) -> str:
            assert value % 2 == 0, "Not even"
            return str(value)

    def index() -> p:
        return p()

    route = Route("/{a}/{b}", index)
    route.param_convertors["a"] = route.param_convertors["b"] = Even()
    app = LudicApp(routes=[route])
    assert app.url_path_for(index, a=2, b=4) == "/2/4"
    with pytest.raises(AssertionError, match="^Not even"):
        app.url_path_for(index, a=2, b=3)
