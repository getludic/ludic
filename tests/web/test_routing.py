from typing import override

import pytest
from starlette.responses import PlainTextResponse
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.html import div
from ludic.web import Endpoint, LudicApp
from ludic.web.datastructures import Headers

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


def test_handler_gets_the_parameters_that_it_declares() -> None:
    app = LudicApp()

    @app.get("/projects/{project}/{section}")
    def show(project: str | None = None, page: str | None = None) -> div:
        return div(repr(project), " ", repr(page))

    @app.post("/projects/{project}/{section}")
    def others(section: str, **kwargs: str) -> div:
        return div(section, " ", repr(kwargs))

    @app.endpoint("/tasks/{id}/{tab}")
    class Task(Endpoint[NoAttrs]):
        @classmethod
        def get(cls, id: str | None = None) -> div:
            return div(repr(id))

        @override
        def render(self) -> div:
            return div()

    client = TestClient(app)
    for path, expected in {
        "/projects/1/a": "'1' None",
        "/projects/1/a?project=2&section=b&page=3": "'1' '3'",
        "/tasks/1/a?id=2": "'1'",
    }.items():
        assert client.get(path).text == f"<div>{expected}</div>", path
    assert client.post("/projects/1/a").text == "<div>a {}</div>"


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
