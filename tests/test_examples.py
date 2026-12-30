import asyncio
import re
from collections.abc import Iterator
from html import unescape
from importlib import import_module
from pathlib import Path
from typing import Any, override
from unittest.mock import AsyncMock, patch
from urllib.parse import urljoin, urlsplit

import pytest
from httpx import Response
from starlette.testclient import TestClient

from ludic.base import BaseElement
from ludic.checks import check_attributes
from ludic.html import div

from .forms import submitted_data

# People copy the examples, so they must do what the checks want.
pytestmark = pytest.mark.filterwarnings("error::ludic.checks.LudicWarning")

EXAMPLES = sorted(
    path.stem
    for path in (Path(__file__).parent.parent / "examples").glob("*.py")
    if path.stem != "__init__"
)
FOREIGN_HOST = "foreign.example"
FOLLOWED_URL = re.compile(r'\b(?:hx-get|href|src)="([^"]+)"')


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    """Check also the examples without ``LudicApp(debug=True)``."""
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def test_type_checkers_are_never_turned_off() -> None:
    for name in EXAMPLES:
        source = (Path(__file__).parent.parent / f"examples/{name}.py").read_text(
            "utf-8"
        )
        assert not re.search(r"\b(type|ty): *ignore", source), name


class ExampleClient(TestClient):
    """Sends a forged Host header, which must not get into any response.

    Coding agents copy the examples, so they must follow the advice on host
    header poisoning in ``skills/ludic/SKILL.md``.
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


def test_every_example_is_in_the_table() -> None:
    readme = (Path(__file__).parent.parent / "examples" / "README.md").read_text(
        "utf-8"
    )
    rows = re.findall(r"^\| \[`(\w+)\.py`\]\(\1\.py\) \| \w", readme, re.MULTILINE)
    assert sorted(rows) == EXAMPLES, "Add the example to examples/README.md"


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


def test_boats() -> None:
    from examples.boats import app

    with ExampleClient(app) as client:
        page = client.get("/").text
        assert 'value="1" checked="checked"' in page
        assert "€9<" in page

        page = client.get("/?hours=2").text
        assert 'value="2" checked="checked"' in page
        assert "€18<" in page
        assert client.get("/?hours=x").status_code == 400


def test_books() -> None:
    from examples.books import app, books

    with patch("examples.books.books", [*books]), ExampleClient(app) as client:
        assert "<td>Dracula</td><td>1897</td>" in client.get("/").text

        book = {"title": "<Ulysses>", "year": "1922"}
        row = "<tr><td>&lt;Ulysses&gt;</td><td>1922</td></tr>"
        assert client.post("/books", data=book).text == row
        assert f"{row}</tbody>" in client.get("/").text


def test_browser_dialogs() -> None:
    from examples.browser_dialogs import app

    with ExampleClient(app) as client:
        page = client.get("/")
        assert 'hx-post="/greet/"' in page.text
        assert "hx-prompt=" in page.text
        assert "hx-confirm=" in page.text
        assert 'hx-target="#greeting"' in page.text
        assert 'hx-swap="innerHTML"' in page.text
        assert 'id="greeting"' in page.text

        response = client.post("/greet/", headers={"HX-Prompt": " Ada <L> "})
        assert response.status_code == 200
        assert response.text == "<p>Hello, <strong>Ada &lt;L&gt;</strong>!</p>"
        assert "<strong>guest</strong>" in client.post("/greet/").text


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
        response = client.delete("/people/1", headers={"HX-Request": "true"})
        # With 204, htmx would leave the row in the page
        assert (response.status_code, response.text) == (200, "")
        assert client.delete("/people/123").status_code == 404
        assert db.people.get("1") is None


def test_edit_row() -> None:
    from examples.edit_row import app, db

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/people/").status_code == 200
        assert client.get("/people/1").status_code == 200
        form = client.get("/people/1/form/")
        assert form.status_code == 200
        assert form.text.count("<input ") == form.text.count("aria-label=") == 2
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


def test_server_sent_events() -> None:
    from examples.server_sent_events import app, count, to_event

    with ExampleClient(app) as client:
        page = client.get("/").text
        assert 'sse-connect="/events"' in page
        assert 'sse-swap="message" hx-swap="innerHTML"' in page

    async def get_first_event() -> str:
        # The stream has no end, so the client would wait for it forever
        return await anext(count())

    assert asyncio.run(get_first_event()) == (
        "event: message\ndata: <pre>Count: 0\ndata: This is the second line.</pre>\n\n"
    )

    # A text cannot end the event and start another one
    text = "a\r\nb\rc\n\nevent: admin\ndata: <b>"
    assert to_event(div(text), "chat") == (
        "event: chat\ndata: <div>a\ndata: b\ndata: c\ndata: \n"
        "data: event: admin\ndata: data: &lt;b&gt;</div>\n\n"
    )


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


def test_active_search() -> None:
    from examples.active_search import app, load_contacts

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200

        all_results = client.get("/search/")
        assert all_results.status_code == 200
        assert all_results.text.count("<tr") == min(len(load_contacts()), 50) + 1

        assert client.get("/search/", params={"search": "smith"}).status_code == 200

        empty = client.get("/search/", params={"search": "zzzznomatch"})
        assert empty.status_code == 200
        assert "No matching contacts." in empty.text


def test_inline_validation() -> None:
    from examples.inline_validation import app

    invalid, taken = "Please enter a valid email", "That email is already taken"

    with ExampleClient(app) as client:
        index = client.get("/")
        assert index.status_code == 200
        assert 'hx-post="/contact/email/"' in index.text
        assert 'class="error"' not in index.text

        for url in ("/contact/email/", "/contact/"):
            for email, error in (("", invalid), ("a@b", invalid), ("a@b.c", taken)):
                response = client.post(url, data={"email": email, "first_name": "Joe"})
                assert response.status_code == 200
                assert 'class="error"' in response.text
                assert error in response.text
                assert not email or f'value="{email}"' in response.text
        assert 'value="Joe"' in response.text

        escaped = client.post("/contact/email/", data={"email": '"><script>'})
        assert 'value="&quot;&gt;&lt;script&gt;"' in escaped.text

        # The longest allowed email is checked, a longer one is rejected right away.
        assert 'maxlength="254"' in index.text
        for length, error in ((254, taken), (255, invalid)):
            email = "a@b.".ljust(length, "c")
            assert error in client.post("/contact/email/", data={"email": email}).text
        with patch("examples.inline_validation.re.fullmatch") as fullmatch:
            for url in ("/contact/email/", "/contact/"):
                assert invalid in client.post(url, data={"email": "@" * 100_000}).text
            fullmatch.assert_not_called()

        valid = client.post("/contact/email/", data={"email": "test@test.com"})
        assert 'class="valid"' in valid.text
        assert "error-message" not in valid.text

        assert invalid in client.post("/contact/").text
        signup = client.post("/contact/", data={"email": "test@test.com"})
        assert "Thank you for signing up!" in signup.text


def test_fastapi_example() -> None:
    from examples.fastapi_example import app

    with ExampleClient(app) as client:
        assert client.get("/").status_code == 200
        cars = client.get("/cars/").text
        assert 'hx-target="#models" hx-select="#models"' in cars
        # Only the element with this id replaces the old one, so the label stays
        models = client.get("/models/?manufacturer=audi")
        assert models.status_code == 200
        for text in (cars, models.text):
            assert text.count('id="models"') == text.count('<select id="models"') == 1
        assert client.get("/models/").status_code == 404


def test_progress_bar() -> None:
    from examples.progress_bar import app

    with (
        patch("examples.progress_bar.report", None),
        patch("examples.progress_bar.sleep"),
        ExampleClient(app) as client,
    ):
        assert "Start report" in client.get("/").text

        # The client waits for the background task, but the response body
        # was rendered before it started.
        started = client.post("/start")
        assert started.status_code == 200
        assert "Processed 0 of 4 batches" in started.text
        assert 'hx-trigger="load delay:600ms"' in started.text

        finished = client.get("/job")
        assert "Units sold: 26" in finished.text
        assert "Run again" in finished.text
        assert "hx-trigger" not in finished.text
        assert "Units sold: 26" in client.get("/").text


def test_progress_bar_keeps_a_running_report() -> None:
    from examples.progress_bar import Report, app

    with (
        patch("examples.progress_bar.report", Report(completed=1, units=8)),
        patch("examples.progress_bar.sleep") as sleep,
        ExampleClient(app) as client,
    ):
        before = client.get("/job")
        assert "Processed 1 of 4 batches" in before.text
        assert client.post("/start").text == before.text
        assert client.get("/job").text == before.text
        sleep.assert_not_called()


def test_update_other_content(tmp_path: Path) -> None:
    from examples import update_other_content as demo

    report = tmp_path / "may"
    with patch.object(demo, "REPORT", report):
        with ExampleClient(demo.app) as client:
            page = client.get("/").text
            assert 'hx-post="/may"' in page
            assert 'id="summary"' in page
            assert "hx-swap-oob" not in page
            client.get("/may")
            demo.work()
            assert not report.exists()

            sent = client.post("/may")
            # Even if the reply is lost, a read can recover both fragments.
            waiting = client.get("/may").text
            assert sent.status_code == 200 and sent.text == waiting
            assert 'hx-get="/may"' in waiting
            assert 'hx-swap="outerHTML"' in waiting
            assert 'hx-swap-oob="true"' in waiting
            assert 'id="summary"' in waiting
            assert "Waiting for the worker" in waiting

        demo.work()
        with ExampleClient(demo.app) as client:
            ready = client.get("/may").text
            assert 'hx-swap-oob="true"' in ready
            assert "Order 14 units" in ready
            assert "Order 14 units" in client.get("/").text
            assert client.post("/may").text == ready


def test_value_select() -> None:
    from examples.value_select import app

    with ExampleClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert 'hx-get="/models/"' in page.text
        assert 'hx-target="#models-container"' in page.text
        assert 'hx-swap="outerHTML"' in page.text
        assert "Audi" in page.text
        assert "A1" in page.text

        bmw = client.get("/models/?make=bmw")
        assert bmw.status_code == 200
        assert "325i" in bmw.text
        assert "X5" in bmw.text
        assert "A1" not in bmw.text

        toyota = client.get("/models/?make=toyota")
        assert toyota.status_code == 200
        assert "Tacoma" in toyota.text

        assert client.get("/models/?make=unknown").status_code == 404
