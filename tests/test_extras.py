"""The packages that each extra of Ludic installs."""

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
EXTRAS: dict[str, list[str]] = PROJECT["optional-dependencies"]

FORM = """
from typing import Annotated
from ludic.attrs import Attrs
from ludic.catalog.forms import Fields
from ludic.web.parsers import Parser, ValidationError, not_empty

class Book(Attrs):
    title: Annotated[str, not_empty]
"""
DJANGO = f"""{FORM}
from django.conf import settings
from django.http import QueryDict
settings.configure()
from ludic.contrib.django import LudicMiddleware, LudicResponse
data = QueryDict("title=Emma")
assert Parser[Book](data).validate() == {{"title": "Emma"}}
try:
    Parser[Book](QueryDict("title=")).validate()
except ValidationError as error:
    assert b"Fill in this field." in LudicResponse(
        Fields(data, error.errors, spec=Book)("title")
    ).content
else:
    raise AssertionError
"""
DJANGO_PAGE = """
from django.conf import settings
settings.configure()
from ludic.contrib.django import LudicMiddleware, LudicResponse
assert b"Hi" in LudicResponse(HtmlPage('Hi')).content
"""
FASTAPI = f"""{FORM}
from fastapi import FastAPI
from ludic.contrib.fastapi import add_ludic
from ludic.html import p
app = FastAPI()
add_ludic(app)

@app.post("/")
def save(data: Parser[Book]) -> p:
    return p(data.validate()["title"])
"""
STARLETTE = f"""{FORM}
from ludic.html import p
from ludic.web import LudicApp
app = LudicApp()

@app.post("/")
def save(data: Parser[Book]) -> p:
    return p(data.validate()["title"])
"""
# Sends a form without a client for tests, which is not in any extra
SEND = """
import asyncio

async def send():
    sent = []
    async def receive():
        return {"type": "http.request", "body": b"title=Emma", "more_body": False}
    async def answer(message):
        sent.append(message)
    kind = b"application/x-www-form-urlencoded"
    await app({
        "type": "http", "method": "POST", "path": "/", "raw_path": b"/",
        "query_string": b"", "root_path": "", "scheme": "http",
        "http_version": "1.1", "server": ("test", 80), "client": ("test", 1),
        "headers": [(b"host", b"test"), (b"content-type", kind)],
    }, receive, answer)
    assert sent[0]["status"] == 200, sent
    assert sent[1]["body"] == b"<p>Emma</p>", sent

asyncio.run(send())
"""
# Imports fail as if only the packages of one extra were installed
ONLY = """
import sys
loaded_at_start = [*sys.modules]
from importlib.metadata import packages_distributions, requires
from packaging.requirements import Requirement

def normalize(name):
    return name.lower().replace("_", "-")

allowed, todo = {"packaging"}, [Requirement(x) for x in sys.argv[1:]]
while todo:
    item = todo.pop()
    allowed.add(normalize(item.name))
    for needed in map(Requirement, requires(item.name) or []):
        marker = needed.marker
        if normalize(needed.name) not in allowed and (
            marker is None
            or any(marker.evaluate({"extra": x}) for x in item.extras or {""})
        ):
            todo.append(needed)
blocked = {
    module
    for module, names in packages_distributions().items()
    if not {normalize(name) for name in names} & {*allowed, "ludic"}
}

class Finder:
    def find_spec(self, name, path=None, target=None):
        if name.partition(".")[0] in blocked:
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)

# A file .pth, such as the one of setuptools, can load a package at the start
for name in loaded_at_start:
    if name.partition(".")[0] in blocked:
        del sys.modules[name]  # So an import by Ludic still fails
assert not blocked & {*sys.modules}, blocked & {*sys.modules}
sys.meta_path.insert(0, Finder())
"""


def run_only_with(packages: list[str], code: str) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, "-c", ONLY + code, *PROJECT["dependencies"], *packages]
    return subprocess.run(command, capture_output=True, text=True, cwd=ROOT)  # noqa: S603


def get_names(extra: str) -> set[str]:
    return {item.partition(">")[0] for item in EXTRAS[extra]}


def test_packages_of_the_extras() -> None:
    assert get_names("starlette") == {"starlette", "python-multipart"}
    assert get_names("fastapi") == {"fastapi", "python-multipart"}
    assert get_names("django") == {"django", "starlette"}
    assert get_names("full") == {
        *("starlette", "python-multipart", "uvicorn", "pygments")
    }


@pytest.mark.parametrize(
    ("extra", "code"),
    [
        ("starlette", STARLETTE + SEND),
        ("full", STARLETTE + SEND),
        ("fastapi", FASTAPI + SEND),
        ("django", DJANGO),
    ],
)
def test_form_works_with_only_the_extra(extra: str, code: str) -> None:
    result = run_only_with(EXTRAS[extra], code)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("extra", "removed", "code"),
    [
        ("starlette", "python-multipart", STARLETTE + SEND),
        ("fastapi", "python-multipart", FASTAPI + SEND),
        ("django", "starlette", DJANGO),
    ],
)
def test_no_package_is_there_for_nothing(extra: str, removed: str, code: str) -> None:
    packages = [item for item in EXTRAS[extra] if not item.startswith(removed)]
    result = run_only_with(packages, code)
    assert result.returncode == 1
    assert removed in result.stderr.splitlines()[-1]


@pytest.mark.parametrize(
    ("packages", "code"),
    [
        ([], "assert HtmlPage('Hi').to_html()"),
        (["django"], DJANGO_PAGE),
    ],
)
def test_pages_need_no_starlette(packages: list[str], code: str) -> None:
    code = f"from ludic.catalog import HtmlPage\n{code}"
    result = run_only_with(packages, code)
    assert result.returncode == 0, result.stderr
