from typing import override

import pytest
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.html import div
from ludic.web import Endpoint, LudicApp
from ludic.web.datastructures import Headers, QueryParams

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
