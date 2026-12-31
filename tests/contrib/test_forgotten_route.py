"""A FastAPI application whose routes do not know the elements of Ludic."""

import subprocess
import sys
import warnings
from typing import Annotated, Any

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, InstanceOf, TypeAdapter, ValidationError
from pydantic.errors import PydanticSchemaGenerationError

from ludic.catalog.typography import Paragraph
from ludic.checks import LudicWarning
from ludic.contrib.fastapi import LudicRoute, add_ludic
from ludic.html import div, p


def test_error_says_what_to_do() -> None:
    def page() -> p:
        return p("Hi")

    def pages() -> list[Paragraph] | None:
        return None

    for add in (FastAPI().get("/"), APIRouter().get("/")):
        with pytest.raises(TypeError) as error:
            add(page)
        assert str(error.value) == (
            "p is an element of Ludic, so FastAPI cannot use it as data. If a handler "
            "returns it: Call add_ludic(app) from ludic.contrib.fastapi before the "
            "routes of the application, and create a router with "
            "APIRouter(route_class=LudicRoute)."
        )
        with pytest.raises(TypeError, match=r"^Paragraph is an element of Ludic"):
            add(pages)


def test_both_ways_in_the_message_help() -> None:
    app = FastAPI()
    add_ludic(app)
    router = APIRouter(route_class=LudicRoute)

    @app.get("/")
    @router.get("/router")
    def page() -> p:
        return p("Hi")

    app.include_router(router)
    client = TestClient(app)
    assert client.get("/").text == client.get("/router").text == "<p>Hi</p>"


def test_models_of_pydantic_stay_as_they_were() -> None:
    class Card(BaseModel):
        model_config = ConfigDict(arbitrary_types_allowed=True)
        text: p
        others: list[div | Paragraph] = []

    class Strict(BaseModel):
        text: InstanceOf[p]

    card = Card(text=p("Hi"), others=[div("One")])
    assert card.text == p("Hi") and card.others == [div("One")]
    assert Strict(text=p("Hi")).text == p("Hi")
    for model in (Card, Strict):
        with pytest.raises(ValidationError, match="instance of p"):
            model.model_validate({"text": "Hi"})

    # Whoever catches the error of Pydantic still can
    types: list[Any] = [p, p | None, list[p], Annotated[p, "text"]]
    for type_ in types:
        with pytest.raises(PydanticSchemaGenerationError):
            TypeAdapter(type_)


def test_pydantic_in_a_route() -> None:
    class Card(BaseModel):
        model_config = ConfigDict(arbitrary_types_allowed=True)
        text: p

    app = FastAPI()

    @app.get("/")
    def card() -> InstanceOf[p]:
        return p("Hi")

    @app.post("/", response_model=None)
    def save(data: dict[str, int]) -> Card:
        return Card(text=p("Hi"))


@pytest.mark.parametrize(
    "content", [p("Hi", id="a"), p(), [p("Hi")], {"text": p("Hi")}]
)
def test_warning_without_a_return_type(content: Any) -> None:
    app = FastAPI()

    @app.get("/")
    def page():  # type: ignore[no-untyped-def]
        return content

    with pytest.warns(LudicWarning) as caught:
        response = TestClient(app).get("/")
    assert response.headers["content-type"] == "application/json"
    assert str(caught[0].message) == (
        "FastAPI sends p as JSON and not as HTML. Call add_ludic(app) from "
        "ludic.contrib.fastapi before the routes of the application, and create a "
        "router with APIRouter(route_class=LudicRoute). Inside of other data, write "
        "p(...).to_html()."
    )


def test_no_warning_with_the_route() -> None:
    app = FastAPI()
    add_ludic(app)

    @app.get("/")
    def page():  # type: ignore[no-untyped-def]
        return p("Hi")

    @app.get("/data")
    def data():  # type: ignore[no-untyped-def]
        return {"text": p("Hi").to_html()}

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        client = TestClient(app)
        assert client.get("/").text == "<p>Hi</p>"
        assert client.get("/data").json() == {"text": "<p>Hi</p>"}
        assert [*p("Hi", "there")] == ["Hi", "there"]


def test_ludic_does_not_import_pydantic() -> None:
    code = "import sys, ludic.html, ludic.web; assert 'pydantic' not in sys.modules"
    subprocess.run([sys.executable, "-c", code], check=True)  # noqa: S603
