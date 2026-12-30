"""Uploaded files are open in the handler and closed after the response."""

from collections.abc import AsyncIterator
from typing import Any

import pytest
from starlette.background import BackgroundTask
from starlette.datastructures import FormData, UploadFile
from starlette.responses import PlainTextResponse, StreamingResponse
from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.html import p
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.parsers import Parser

app = LudicApp()
files: list[UploadFile] = []


class PhotoAttrs(Attrs):
    title: str


async def read(form: FormData) -> str:
    file = form["photo"]
    assert isinstance(file, UploadFile)
    files.append(file)
    return (await file.read()).decode()[:7]


@app.post("/form")
async def upload(form: FormData, data: Parser[PhotoAttrs]) -> p:
    return p(data.validate()["title"], " ", await read(form))


@app.post("/sync")
def upload_sync(form: FormData) -> p:
    file = form["photo"]
    assert isinstance(file, UploadFile)
    files.append(file)
    return p("Sea ", file.file.read().decode()[:7])


@app.post("/parser")
async def upload_parser(data: Parser[PhotoAttrs]) -> p:
    return p(data.validate()["title"], " ", await read(data.form_data))


@app.post("/request")
async def upload_request(request: Request, form: FormData) -> p:
    async with request.form() as same:
        assert same is form
        return p("Sea ", await read(form))


@app.post("/stream")
async def upload_stream(form: FormData) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        yield f"<p>Sea {await read(form)}</p>"

    return StreamingResponse(stream())


@app.post("/task")
async def upload_task(form: FormData) -> PlainTextResponse:
    async def task() -> None:
        assert await read(form) == "content"

    return PlainTextResponse("<p>Sea content</p>", background=BackgroundTask(task))


@app.post("/error")
async def upload_error(form: FormData) -> p:
    await read(form)
    raise RuntimeError("Failed")


@app.endpoint("/endpoint")
class Photo(Endpoint[PhotoAttrs]):
    @classmethod
    async def post(cls, form: FormData) -> Photo:
        return cls(title=f"Sea {await read(form)}")

    def render(self) -> p:
        return p(self.attrs["title"])


class PhotoEndpoint(HTTPEndpoint):
    async def post(self, form: FormData) -> p:
        return p("Sea ", await read(form))


app.add_route("/http-endpoint", PhotoEndpoint)


@pytest.mark.parametrize("size", [1, 300_000])  # Large files are on the disk
@pytest.mark.parametrize(
    "path",
    "form sync parser request stream task endpoint http-endpoint".split(),
)
def test_file_is_open_in_the_handler(path: str, size: int) -> None:
    files.clear()
    response = TestClient(app).post(
        f"/{path}", files={"photo": b"content" * size}, data={"title": "Sea"}
    )
    assert response.text == "<p>Sea content</p>"
    assert [file.file.closed for file in files] == [True]


def test_file_is_closed_after_an_error() -> None:
    files.clear()
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/error", files={"photo": b"content"}).status_code == 500
    assert [file.file.closed for file in files] == [True]


def test_file_is_closed_after_a_wrong_form() -> None:
    opened: list[Any] = []

    @app.post("/wrong")
    async def upload_wrong(form: FormData, data: Parser[PhotoAttrs]) -> p:
        opened.append(form["photo"])
        return p(data.validate()["title"])

    response = TestClient(app).post("/wrong", files={"photo": b"content"})
    assert response.status_code == 400
    assert opened[0].file.closed


@pytest.mark.parametrize("annotation", [FormData, Parser[Any]])
@pytest.mark.parametrize(
    ("content_type", "content", "message"),
    [
        ("multipart/form-data", b"--x--", "Missing boundary in multipart."),
        ("multipart/form-data; boundary=x", b"nothing", ""),
        ("application/x-www-form-urlencoded", b"a=1&" * 1001, "Too many fields."),
        (
            "multipart/form-data; boundary=x",
            b'--x\r\nContent-Disposition: form-data; name="a"\r\n\r\n'
            + b"a" * (1024 * 1024 + 1)
            + b"\r\n--x--",
            "Part exceeded maximum size of 1024KB.",
        ),
    ],
    ids=["boundary", "broken", "fields", "size"],
)
def test_form_that_cannot_be_read_is_not_an_error_of_the_server(
    annotation: Any, content_type: str, content: bytes, message: str
) -> None:
    def save(form: Any) -> p:
        return p("saved")

    save.__annotations__["form"] = annotation
    app = LudicApp()
    app.post("/")(save)
    response = TestClient(app).post(
        "/", content=content, headers={"content-type": content_type}
    )
    assert response.status_code == 400
    assert response.text.startswith(message)
