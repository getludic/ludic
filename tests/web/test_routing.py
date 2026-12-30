import asyncio
import json
import re
from collections import UserString
from enum import StrEnum
from html import unescape
from pathlib import PurePosixPath
from typing import Any, override
from urllib.parse import unquote, urljoin, urlsplit

import pytest
from starlette.applications import Starlette
from starlette.convertors import CONVERTOR_TYPES, Convertor
from starlette.requests import Request as StarletteRequest
from starlette.responses import PlainTextResponse
from starlette.routing import Mount as StarletteMount
from starlette.routing import Route as StarletteRoute
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.html import a, div, script
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.datastructures import Headers, QueryParams
from ludic.web.routing import Mount, Route

app = LudicApp()


@app.get("/mandatory-param/{test}")
def mandatory_param(test: str) -> div:
    return div(test)


@app.get("/extract-headers/")
def extract_headers(headers: Headers) -> div:
    return div(headers["X-Foo"])


@app.get("/kw-only-params")
def kw_only_params(*, bar: str | None) -> div:
    return div(bar or "nothing")


@app.get("/invalid-signature")
def invalid_signature(*, bar: str | int) -> div:
    return div(bar or "nothing")


@app.get("/query-params")
def query_params(page: int | None = 1, *, params: QueryParams) -> div:
    return div(repr(page), " ", repr(params.getlist("tag")))


@app.get("/query-default")
def query_default(page: str | None = "1", tag: str | None = None) -> div:
    return div(repr(page), " ", repr(tag))


@app.get("/optional-path-param/{test}")
def optional_path_param(test: str | None, page: str | None) -> div:
    return div(repr(test), " ", repr(page))


@app.endpoint("/endpoint-params/{id}")
class EndpointParams(Endpoint[NoAttrs]):
    @classmethod
    def get(cls, id: str | None, page: str | None = "1") -> div:
        return div(repr(id), " ", repr(page))

    @override
    def render(self) -> div:
        return div()


def test_mandatory_param() -> None:
    with TestClient(app) as client:
        response = client.get("/mandatory-param/value")
        assert response.content.decode("utf-8") == "<div>value</div>"


def test_extract_headers() -> None:
    with TestClient(app) as client:
        response = client.get("/extract-headers", headers={"X-Foo": "x-foo-value"})
        assert response.content.decode("utf-8") == "<div>x-foo-value</div>"


def test_kw_only_params() -> None:
    with TestClient(app) as client:
        response = client.get("/kw-only-params?bar=something")
        assert response.content.decode("utf-8") == "<div>something</div>"
        response = client.get("/kw-only-params")
        assert response.content.decode("utf-8") == "<div>nothing</div>"


def test_query_params_are_not_converted() -> None:
    """The skill in ``skills/ludic`` documents this behavior."""
    with TestClient(app) as client:
        response = client.get("/query-params?page=2&tag=a&tag=b")
        assert response.text == "<div>'2' ['a', 'b']</div>"
        assert client.get("/query-params?page=").text == "<div>'' []</div>"
        assert client.get("/query-params").text == "<div>1 []</div>"


def test_query_param_default() -> None:
    with TestClient(app) as client:
        for path, expected in {
            "/query-default": "'1' None",
            "/query-default?page=2&tag=a": "'2' 'a'",
            "/query-default?page=": "'' None",
        }.items():
            assert client.get(path).text == f"<div>{expected}</div>", path


def test_path_param_wins_over_query_param() -> None:
    with TestClient(app) as client:
        for path, expected in {
            "/optional-path-param/a": "'a' None",
            "/optional-path-param/a?test=b&page=2": "'a' '2'",
        }.items():
            assert client.get(path).text == f"<div>{expected}</div>", path


def test_endpoint_params() -> None:
    with TestClient(app) as client:
        for path, expected in {
            "/endpoint-params/a": "'a' '1'",
            "/endpoint-params/a?id=b&page=2": "'a' '2'",
            "/endpoint-params/a?page=": "'a' ''",
        }.items():
            assert client.get(path).text == f"<div>{expected}</div>", path


def test_invalid_signature() -> None:
    with TestClient(app) as client, pytest.raises(TypeError):
        client.get("/invalid-signature?bar=something")


@pytest.mark.parametrize(
    "value", ["1?a=b", "1#", "a%2Fb", "a b", "ž", "\\x.com", "a@b.c:1,2;x=1&y"]
)
def test_parameters_of_paths_are_quoted(value: str) -> None:
    def item(id: str) -> div:
        return div(id)

    def links(request: Request) -> div:
        x = request.query_params["x"]
        urls = [
            request.url_path_for("item", id=x),
            request.url_for("item", id=x).path,
            str(request.url_for("item", id=x)),
            request.url_path_for("in:nested", id=x, org=x),
        ]
        return div(*[a("a", href=url) for url in urls])

    nested = Route("/{id}", item, name="nested")
    client = TestClient(
        LudicApp(
            routes=[
                Route("/links", links),
                Route("/items/{id}", item, name="item"),
                Mount("/in/{org}", routes=[nested], name="in"),
            ]
        )
    )
    page = client.get("/links", params={"x": value}).text
    urls = [unescape(url) for url in re.findall('href="([^"]*)"', page)]
    assert len(urls) == 4
    for url in urls:
        address = urlsplit(url)
        assert unquote(address.path.rpartition("/")[2]) == value
        assert not address.query and not address.fragment
        assert address.netloc in ("", "testserver")


def show(name: str) -> div:
    return div(f"{name!r}")


def show_in(org: str, name: str) -> div:
    return div(f"{org!r} {name!r}")


values = LudicApp(
    routes=[
        Route("/items/{name}/edit", show, name="item"),
        Route("/hidden/.{name}", show, name="hidden"),
        Route("/files/{name:path}", show, name="file"),
        Mount("/in/{org}", routes=[Route("/{name}", show_in, name="show")], name="in"),
        Mount("/static", app=PlainTextResponse("static"), name="static"),
        Route("/{name:path}", show, name="any"),
    ]
)


@pytest.mark.parametrize(
    ("name", "params", "url"),
    [
        ("item", {"name": ".."}, "/items/%252E%252E/edit"),
        ("item", {"name": "."}, "/items/%252E/edit"),
        ("item", {"name": "%2E%2e"}, "/items/%252E%252e/edit"),
        ("item", {"name": "..."}, "/items/.../edit"),
        ("item", {"name": ".a."}, "/items/.a./edit"),
        ("hidden", {"name": "."}, "/hidden/%252E%252E"),
        ("file", {"name": "a/../../b"}, "/files/a/%252E%252E/%252E%252E/b"),
        ("in:show", {"org": "..", "name": "."}, "/in/%252E%252E/%252E"),
        ("static", {"path": "../a"}, "/static/%252E%252E/a"),
        ("any", {"name": ".."}, "/%252E%252E"),
    ],
)
def test_dots_do_not_change_the_path(
    name: str, params: dict[str, str], url: str
) -> None:
    path = values.url_path_for(name, **params)
    assert path == url
    assert path.protocol == ("" if name == "static" else "http")
    # Clients resolve dots like browsers do, so this must be the same address
    client = TestClient(values)
    assert urlsplit(str(client.get(path).url)).path == url
    assert urljoin("http://a.b/c/d", path) == f"http://a.b{url}"


@pytest.mark.parametrize("value", ["/x.com", "//x.com/a", "/", "a//b"])
def test_slash_at_the_start_of_a_path_is_quoted(value: str) -> None:
    client = TestClient(values)
    for name in ("any", "file"):
        path = values.url_path_for(name, name=value)
        assert not urlsplit(path).netloc
        assert "//" not in path or value == "a//b"
        assert unescape(client.get(path).text) == f"<div>{value!r}</div>"


class SlugConvertor(Convertor[str]):
    regex = "[a-z0-9-]+"

    def convert(self, value: str) -> str:
        return value

    def to_string(self, value: str) -> str:
        return re.sub("[^a-z0-9]+", "-", value.lower()).strip("-")


class LowerConvertor(Convertor[str]):
    regex = "[^/]+"

    def convert(self, value: str) -> str:
        return value

    def to_string(self, value: str) -> str:
        return value.lower()


class Color(StrEnum):
    RED = "red?"


class ColorConvertor(Convertor[Color]):
    regex = "[a-z]+"

    def convert(self, value: str) -> Color:
        return Color[value.upper()]

    def to_string(self, value: Color) -> str:
        return value.name.lower()


@pytest.fixture
def pages(monkeypatch: pytest.MonkeyPatch) -> LudicApp:
    for name, convertor in {
        "slug": SlugConvertor(),
        "lower": LowerConvertor(),
        "color": ColorConvertor(),
    }.items():
        monkeypatch.setitem(CONVERTOR_TYPES, name, convertor)

    def page(request: Request) -> PlainTextResponse:
        return PlainTextResponse(repr([*request.path_params.values()]))

    static = LudicApp(routes=[Route("/{path:path}", page)])
    return LudicApp(
        routes=[
            Route("/items/", page, name="items"),
            Route("/items/{name}", page, name="item"),
            Route("/items/{name}/edit", page, name="edit"),
            Route("/browse/{path:path}", page, name="browse"),
            Route("/posts/{title:slug}", page, name="post"),
            Route("/lower/{title:lower}", page, name="lower"),
            Route("/colors/{color:color}", page, name="color"),
            Route("/both/{name}/{path:path}", page, name="both"),
            Mount("/static", app=static, name="static"),
        ]
    )


def open_page(app: LudicApp, path: str) -> str:
    """Open the page like a browser and a real server, which decodes the path once.

    ``TestClient`` decodes it twice, so it hides mistakes.
    """
    url = urlsplit(urljoin("http://a.b/", path))
    scope = {
        "type": "http",
        "method": "GET",
        "path": unquote(url.path),
        "query_string": url.query.encode(),
        "headers": [],
    }
    sent: list[Any] = []

    async def receive() -> Any:
        return {"type": "http.request"}

    async def send(message: Any) -> None:
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    assert sent[0]["status"] == 200, path
    return b"".join(message.get("body", b"") for message in sent).decode()


@pytest.mark.parametrize(
    ("name", "params", "url", "value"),
    [
        ("browse", {"path": PurePosixPath("a").parent}, "/browse/", ""),
        ("browse", {"path": "."}, "/browse/", ""),
        ("browse", {"path": "a/b/.."}, "/browse/a/", "a/"),
        ("browse", {"path": "a/.."}, "/browse/", ""),
        ("browse", {"path": "/../b"}, "/browse/b", "b"),
        ("browse", {"path": "./a?/./b"}, "/browse/a%3F/b", "a?/b"),
        ("browse", {"path": UserString("a?/../b?")}, "/browse/b%3F", "b?"),
        ("static", {"path": "."}, "/static/", ""),
        ("static", {"path": "./style.css"}, "/static/style.css", "style.css"),
        ("static", {"path": "css/../js/x.js"}, "/static/js/x.js", "js/x.js"),
        ("both", {"name": ".", "path": "."}, "/both/%252E/", None),
        # They would lead to another page
        ("browse", {"path": ".."}, "/browse/%252E%252E", "%2E%2E"),
        (
            "browse",
            {"path": "../../items/"},
            "/browse/%252E%252E/%252E%252E/items/",
            None,
        ),
        (
            "browse",
            {"path": "a/../../items/"},
            "/browse/a/%252E%252E/%252E%252E/items/",
            None,
        ),
        ("item", {"name": "."}, "/items/%252E", "%2E"),
        ("edit", {"name": "."}, "/items/%252E/edit", "%2E"),
        ("edit", {"name": ".."}, "/items/%252E%252E/edit", "%2E%2E"),
        # Own convertors
        ("post", {"title": "Hello, World!"}, "/posts/hello-world", "hello-world"),
        ("post", {"title": "100% Cotton"}, "/posts/100-cotton", "100-cotton"),
        ("lower", {"title": "Who?#"}, "/lower/who%3F%23", "who?#"),
        ("lower", {"title": "A%2E"}, "/lower/a%252e", "a%2e"),
        ("lower", {"title": "a?"}, "/lower/a%3F", "a?"),
        ("color", {"color": Color.RED}, "/colors/red", None),
        ("item", {"name": Color.RED}, "/items/red%3F", "red?"),
        ("static", {"path": Color.RED}, "/static/red%3F", "red?"),
    ],
)
def test_values_that_people_write(
    pages: LudicApp, name: str, params: dict[str, Any], url: str, value: str | None
) -> None:
    path = pages.url_path_for(name, **params)
    assert path == url
    assert urlsplit(urljoin("http://a.b/", path)).path == url
    text = open_page(pages, path)
    if value is not None:
        assert text == repr([value])


def test_empty_path_at_the_start() -> None:
    """The address must not start with two slashes, which is another server."""
    app = LudicApp(routes=[Route("/{name:path}/edit", show, name="edit")])
    for name in ("", ".", "a/.."):
        path = app.url_path_for("edit", name=name)
        assert path == "/%2Fedit"
        assert open_page(app, path) == "<div>''</div>"


def test_mount_removes_slashes_at_the_start() -> None:
    for path in ("x.css", "/x.css", "//x.css", PurePosixPath("/x.css")):
        assert values.url_path_for("static", path=path) == "/static/x.css"
    assert values.url_path_for("in", org="a?", path="/b") == "/in/a%3F/b"


def test_other_objects_in_paths_are_quoted_too() -> None:
    assert values.url_path_for("file", name=PurePosixPath("a?/#")) == "/files/a%3F/%23"


def test_objects_with_a_text_are_quoted() -> None:
    text = UserString("/a?")
    assert values.url_path_for("item", name=UserString("a?")) == "/items/a%3F/edit"
    assert values.url_path_for("file", name=text) == "/files/%2Fa%3F"
    assert values.url_path_for("item", name=1.5) == "/items/1.5/edit"


def test_parameters_of_paths_are_quoted_for_handlers() -> None:
    """In all routes, also in those of Starlette."""

    def item(id: str) -> div:
        return div(id)

    def plain(request: StarletteRequest) -> PlainTextResponse:
        return PlainTextResponse(request.path_params["id"])

    inner = LudicApp(routes=[Route("/{id}", item)])
    app = Starlette(
        routes=[
            StarletteRoute("/plain/{id}", plain),
            StarletteMount("/in/{org}", app=inner),
        ]
    )

    @inner.get("/")
    def links(request: Request, org: str) -> div:
        url = request.url_path_for(item, org=org, id="1#")
        return div(url, " ", request.url_path_for(plain, id="1#"))

    text = "<div>/in/a%3F/1%23 /plain/1%23</div>"
    assert TestClient(app).get("/in/a%3F/").text == text


def test_quoted_mount_of_the_same_app_twice() -> None:
    def index(request: Request) -> div:
        return div(request.url_path_for(index))

    inner = LudicApp(routes=[Route("/", index)])
    app = LudicApp(routes=[Mount("/a", app=inner), Mount("/b c", app=inner)])
    assert TestClient(app).get("/b%20c/").text == "<div>/b c/</div>"


@pytest.mark.parametrize(
    "value", ["O'Hara & co", "js:alert(1)", "javascript:alert(1)", "</script>", "`${x}"]
)
def test_address_stays_the_same_in_every_place(value: str) -> None:
    def item(name: str) -> div:
        return div(name)

    app = LudicApp(routes=[Route("/files/{name:path}", item, name="item")])
    url = app.url_path_for("item", name=value)
    assert type(url) is not str
    for address in (url, f"{url}?page=2&sort=a"):
        for text in (address, t"{address}"):
            for name in ("href", "hx_get", "action", "src"):
                attrs: dict[str, Any] = {name: text}
                html = div(**attrs).to_html().split('"')[1]
                assert unescape(html) == address
        for code in (t"go({address})", t"go('{address}')", t"go(`{address}`)"):
            text = script(code).to_html().removeprefix("<script>go(")
            text = text.removesuffix(")</script>")[1:-1]
            # The slashes and other characters can be written as escapes
            assert json.loads(f'"{text}"') == address


def test_other_parameters_of_paths_stay_the_same() -> None:
    def item(path: str) -> div:
        return div(path)

    app = LudicApp(
        routes=[
            Route("/files/{path:path}", item, name="files"),
            Route("/numbers/{path:int}", item, name="numbers"),
        ]
    )
    assert app.url_path_for("files", path="a/b.txt") == "/files/a/b.txt"
    assert app.url_path_for("numbers", path=1) == "/numbers/1"


def test_handler_gets_the_parameters_that_it_declares() -> None:
    app = LudicApp()
    path = "/projects/{project_id:int}/tasks/{id}"

    @app.get(path)
    def show(id: str) -> div:
        return div(id)

    @app.post(path)
    def with_default(id: str = "default", project: str = "none") -> div:
        return div(id, " ", project)

    @app.put(path)
    def optional(project_id: int | None = None) -> div:
        return div(repr(project_id))

    @app.patch(path)
    def others(id: str, **kwargs: Any) -> div:
        return div(id, " ", repr(kwargs))

    @app.delete(path)
    def nothing(**kwargs: Any) -> div:
        return div(repr(kwargs))

    client = TestClient(app)
    assert client.get("/projects/1/tasks/a").text == "<div>a</div>"
    assert client.post("/projects/1/tasks/a").text == "<div>a none</div>"
    assert client.put("/projects/1/tasks/a?project_id=9").text == "<div>1</div>"
    assert client.patch("/projects/1/tasks/a").text == "<div>a {}</div>"
    assert client.delete("/projects/1/tasks/a").text == "<div>{}</div>"


def test_endpoint_gets_the_parameters_that_it_declares() -> None:
    class Task(Endpoint[NoAttrs]):
        @classmethod
        def get(cls, id: str) -> div:
            return div(id)

        @override
        def render(self) -> div:
            return div()

    def show(id: str) -> div:
        return div(id)

    tasks = LudicApp()
    tasks.endpoint("/tasks/{id}/{tab}")(Task)
    tasks.add_route("/{id}", show)
    app = LudicApp()
    app.mount("/projects/{project_id}", tasks)

    client = TestClient(app)
    assert client.get("/projects/1/tasks/a/files").text == "<div>a</div>"
    assert client.get("/projects/1/b").text == "<div>b</div>"


def test_endpoint_head_handler() -> None:
    local_app = LudicApp()

    @local_app.endpoint("/both")
    class Both(Endpoint[NoAttrs]):
        @classmethod
        def get(cls) -> PlainTextResponse:
            return PlainTextResponse("body", headers={"X-Handler": "get"})

        @classmethod
        def head(cls) -> PlainTextResponse:
            return PlainTextResponse("", headers={"X-Handler": "head"})

        @override
        def render(self) -> div:
            return div()

    @local_app.endpoint("/head-only")
    class HeadOnly(Endpoint[NoAttrs]):
        @classmethod
        def head(cls) -> PlainTextResponse:
            return PlainTextResponse("", headers={"X-Handler": "head-only"})

        @override
        def render(self) -> div:
            return div()

    @local_app.endpoint("/get-only")
    class GetOnly(Endpoint[NoAttrs]):
        @classmethod
        def get(cls) -> PlainTextResponse:
            return PlainTextResponse("body", headers={"X-Handler": "get-only"})

        @override
        def render(self) -> div:
            return div()

    client = TestClient(local_app)

    r_both = client.head("/both")
    assert r_both.status_code == 200
    assert r_both.headers["X-Handler"] == "head"

    r_head_only = client.head("/head-only")
    assert r_head_only.status_code == 200
    assert r_head_only.headers["X-Handler"] == "head-only"

    r_get_only = client.head("/get-only")
    assert r_get_only.status_code == 200
    assert r_get_only.headers["X-Handler"] == "get-only"
