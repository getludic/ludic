import functools
import warnings
from collections.abc import Iterator
from typing import override

import pytest
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.base import BaseElement
from ludic.checks import LudicWarning, check_attributes
from ludic.html import p
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.datastructures import QueryParams
from ludic.web.handler_checks import UnfilledParameterWarning, check_query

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
