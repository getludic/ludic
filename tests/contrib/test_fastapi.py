import pytest
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from ludic.attrs import GlobalAttrs
from ludic.catalog.layouts import Center, Stack
from ludic.components import Blank, Component
from ludic.contrib.fastapi import LudicRoute
from ludic.html import div, p, span
from ludic.types import AnyChildren
from ludic.web import Request

app = FastAPI()
app.router.route_class = LudicRoute


class MyTestComponent(Component[AnyChildren, GlobalAttrs]):
    classes = ["test"]
    styles = {".test": {"display": "block"}}

    def render(self) -> Center:
        return Center(
            Stack(*self.children, **self.attrs),
            style={"padding-block": self.theme.sizes.l},
        )


@app.get("/component")
async def return_component() -> div:
    return div(span("Hello"), p("World"))


@app.get("/dict", response_model=None)
async def return_dict() -> dict[str, str]:
    return {"message": "Hello World"}


@app.get("/custom-response")
async def return_custom_response() -> Response:
    return Response(content="Custom", media_type="text/plain")


@app.get("/nested")
async def nested_components() -> div:
    return div(p("Level 1", span("Level 2", div("Level 3"))), id="root")


@app.get("/t-string")
async def t_string_test() -> span:
    return span(t"Result: {p('This is a test')}")


@app.get("/status-code", status_code=202)
async def status_code_test() -> span:
    return span("this is a test")


@app.get("/blank-component")
async def blank_component() -> Blank[span]:
    return Blank(span("this is a test"))


@app.get("/url-for-call")
async def url_for_call(request: Request) -> span:
    return span(str(request.url_for(blank_component)))


@app.get("/use-component")
async def use_component() -> MyTestComponent:
    return MyTestComponent(span("inside-span"), id="test-component-1234")


def test_auto_component_conversion() -> None:
    client = TestClient(app)
    response = client.get("/component")

    assert response.status_code == 200
    assert response.content == b"<div><span>Hello</span><p>World</p></div>"
    assert response.headers["content-type"] == "text/html; charset=utf-8"


def test_non_component_responses() -> None:
    client = TestClient(app)

    response = client.get("/dict")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello World"}

    response = client.get("/custom-response")
    assert response.status_code == 200
    assert response.content == b"Custom"
    assert response.headers["content-type"] == "text/plain; charset=utf-8"


def test_nested_components() -> None:
    client = TestClient(app)
    response = client.get("/nested")

    assert response.status_code == 200
    assert (
        b'<div id="root"><p>Level 1<span>Level 2<div>Level 3</div></span></p></div>'
        in response.content
    )


def test_formatter_cleanup_with_t_string() -> None:
    client = TestClient(app)
    response = client.get("/t-string")

    assert response.status_code == 200
    assert b"Result: <p>This is a test</p>" in response.content


def test_return_different_status_code() -> None:
    client = TestClient(app)
    response = client.get("/status-code")

    assert response.status_code == 202


@app.get("/with-status")
async def with_status() -> tuple[span, int]:
    return span("gone"), 410


@app.get("/with-headers", status_code=202)
def with_headers() -> tuple[MyTestComponent, dict[str, str]]:
    return MyTestComponent(), {"HX-Trigger": "saved"}


@app.get("/with-both")
def with_both():  # type: ignore[no-untyped-def]
    return span("a"), 201, {"HX-Trigger": {"saved": 1}}


@app.get("/wrong-order", response_model=None)
def wrong_order() -> tuple[int, span]:
    return 404, span("a")


@app.get("/pair")
def pair() -> tuple[int, str]:
    return 1, "a"


@app.get("/empty-pair")
def empty_pair() -> tuple[()]:
    return ()


def test_tuples_with_an_element() -> None:
    client = TestClient(app)

    response = client.get("/with-status")
    assert (response.status_code, response.text) == (410, "<span>gone</span>")

    response = client.get("/with-headers")
    assert response.status_code == 202
    assert response.headers["HX-Trigger"] == "saved"

    response = client.get("/with-both")
    assert (response.status_code, response.text) == (201, "<span>a</span>")
    assert response.headers["HX-Trigger"] == '{"saved": 1}'

    with pytest.raises(ValueError, match=r"\(int, span\)\. Return \(element, status\)"):
        client.get("/wrong-order")


def test_other_tuples_stay_json() -> None:
    client = TestClient(app)
    assert client.get("/pair").json() == [1, "a"]
    assert client.get("/empty-pair").json() == []


def test_blank_component() -> None:
    client = TestClient(app)
    response = client.get("/blank-component")

    assert response.status_code == 200


def test_url_for_call() -> None:
    client = TestClient(app)
    response = client.get("/url-for-call")

    assert response.status_code == 200


def test_use_component() -> None:
    client = TestClient(app)
    response = client.get("/use-component")

    assert response.status_code == 200
    assert b"test-component-1234" in response.content


def test_context_set_in_render_does_not_stay_on_a_shared_component() -> None:
    class ShowsUser(Component[AnyChildren, GlobalAttrs]):
        def render(self) -> p:
            return p(str(self.context.get("user")))

    class SetsUser(Component[AnyChildren, GlobalAttrs]):
        def render(self) -> div:
            if user := next(users):
                self.context["user"] = user
            return div(ShowsUser())

    users = iter(["first", None] * 2)
    shared = SetsUser()

    @app.get("/shared")
    async def return_shared() -> SetsUser:
        return shared

    @app.get("/shared-inside")
    def return_shared_inside() -> div:
        return div(shared)

    client = TestClient(app)
    for path in ("/shared", "/shared-inside"):
        assert "<p>first</p>" in client.get(path).text
        assert "<p>None</p>" in client.get(path).text
