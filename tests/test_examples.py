import re
from html import unescape
from importlib import import_module
from pathlib import Path
from typing import Any, override
from unittest.mock import AsyncMock, patch
from urllib.parse import urljoin, urlsplit

import pytest
from httpx import Response
from starlette.testclient import TestClient

from .forms import submitted_data

EXAMPLES = sorted(
    path.stem
    for path in (Path(__file__).parent.parent / "examples").glob("*.py")
    if path.stem != "__init__"
)
FOREIGN_HOST = "foreign.example"
FOLLOWED_URL = re.compile(r'\b(?:hx-get|href|src)="([^"]+)"')


class ExampleClient(TestClient):
    """Sends a forged Host header, which must not get into any response.

    Coding agents copy the examples, so they must follow the advice on host
    header poisoning in the ``ludic-web`` skill.
    """

    def __init__(self, app: Any) -> None:
        super().__init__(app, base_url=f"http://{FOREIGN_HOST}")

    @override
    def request(self, *args: Any, **kwargs: Any) -> Response:
        response: Response = super().request(*args, **kwargs)
        assert FOREIGN_HOST not in response.text, (
            "The response contains an absolute URL built from the Host header. "
            "Use request.url_path_for(...) or the .path of url_for(...)."
        )
        return response


@pytest.mark.parametrize("name", EXAMPLES)
def test_urls_do_not_depend_on_the_host_header(name: str) -> None:
    app = import_module(f"examples.{name}").app
    queue, seen = ["/"], set[str]()

    # Follow the URLs in the responses, each path once. Lazy loading sleeps.
    with patch("asyncio.sleep", AsyncMock()), ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        while queue:
            url = queue.pop()
            if (path := urlsplit(url).path) in seen:
                continue
            seen.add(path)
            for match in FOLLOWED_URL.findall(client.get(url).text):
                target = urljoin(url, unescape(match))
                if not urlsplit(target).netloc:
                    queue.append(target)


def test_bulk_update() -> None:
    from examples.bulk_update import app, db

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/people/").status_code == 200
        assert db.people["1"].active
        assert db.people["2"].active
        assert db.people["3"].active
        assert not db.people["4"].active

        activate_data = {"active:id:1": "on", "active:id:2": "on"}
        assert client.post("/people/", data=activate_data).status_code == 200
        assert db.people["1"].active
        assert db.people["2"].active
        assert not db.people["3"].active
        assert not db.people["4"].active


def test_click_to_edit() -> None:
    from examples.click_to_edit import app, db

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/contacts/1").status_code == 200
        assert client.get("/contacts/1/form/").status_code == 200
        assert client.get("/contacts/123").status_code == 404
        assert client.get("/contacts/123/form/").status_code == 404
        assert db.contacts["1"].first_name == "John"

        edit_data = {
            "first_name": "Test",
            "last_name": "Doe",
            "email": "test@example.com",
        }
        assert client.put("/contacts/1", data=edit_data).status_code == 200
        assert db.contacts["1"].first_name == "Test"


def test_click_to_edit_unchanged() -> None:
    from examples.click_to_edit import app, db

    db.contacts["1"].last_name = ""
    before = db.contacts["1"].to_dict()
    with ExampleClient(app) as client:
        data = submitted_data(client.get("/contacts/1/form/").text)
        assert data.keys() == {"first_name", "last_name", "email"}
        assert client.put("/contacts/1", data=data).status_code == 200
    assert db.contacts["1"].to_dict() == before


def test_bulk_update_unchanged() -> None:
    from examples.bulk_update import app, db

    before = {id: person.to_dict() for id, person in db.people.items()}
    assert {person["active"] for person in before.values()} == {True, False}
    with ExampleClient(app) as client:
        page = client.get("/people/").text
        assert page.count('type="checkbox"') == len(before)
        response = client.post("/people/", data=submitted_data(page))
        assert "Activated 0, deactivated 0" in response.text
    assert {id: person.to_dict() for id, person in db.people.items()} == before


def test_edit_row_unchanged() -> None:
    from examples.edit_row import app, db

    before = db.people["1"].to_dict()
    with ExampleClient(app) as client:
        data = submitted_data(client.get("/people/1/form/").text)
        assert data.keys() == {"name", "email"}
        assert client.put("/people/1", data=data).status_code == 200
    assert db.people["1"].to_dict() == before


def test_click_to_load() -> None:
    from examples.click_to_load import app

    with ExampleClient(app) as client:
        index = client.get("/")
        assert index.status_code == 200
        assert 'hx-get="/contacts/?page=2"' in index.text
        assert client.get("/contacts/").status_code == 200
        second_page = client.get("/contacts/?page=2")
        assert second_page.status_code == 200
        assert 'hx-get="/contacts/?page=3"' in second_page.text


def test_delete_row() -> None:
    from examples.delete_row import app, db

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/people/").status_code == 200
        assert client.delete("/people/1").status_code == 204
        assert client.delete("/people/123").status_code == 404
        assert db.people.get("1") is None


def test_edit_row() -> None:
    from examples.edit_row import app, db

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/people/").status_code == 200
        assert client.get("/people/1").status_code == 200
        assert client.get("/people/1/form/").status_code == 200
        assert client.get("/people/123").status_code == 404
        assert client.get("/people/123/form/").status_code == 404

        assert db.people["1"].name == "Joe Smith"
        edit_data = {"name": "Test", "email": "test@example.com"}
        assert client.put("/people/1", data=edit_data).status_code == 200
        assert db.people["1"].name == "Test"
        assert db.people["1"].email == "test@example.com"


def test_lazy_loading() -> None:
    from examples.lazy_loading import app

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        response = client.get("/load/0")
        assert response.status_code == 200
        assert b"Content Loaded" in response.content


def test_infinite_scroll() -> None:
    from examples.infinite_scroll import app

    with ExampleClient(app) as client:
        index = client.get("/")
        assert index.status_code == 200
        assert 'hx-get="/contacts/?page=2"' in index.text
        assert client.get("/contacts/").status_code == 200
        second_page = client.get("/contacts/?page=2")
        assert second_page.status_code == 200
        assert 'hx-get="/contacts/?page=3"' in second_page.text


def test_fastapi_example() -> None:
    from examples.fastapi_example import app

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/cars/").status_code == 200
        assert client.get("/models/?manufacturer=audi").status_code == 200
        assert client.get("/models/").status_code == 404
