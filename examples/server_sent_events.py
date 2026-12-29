import asyncio
import re
from collections.abc import AsyncIterator

from examples import Page

from ludic.base import BaseElement
from ludic.catalog.headers import H1, H2
from ludic.catalog.quotes import Quote
from ludic.html import div, pre, script
from ludic.web import LudicApp, Request
from ludic.web.responses import StreamingResponse

app = LudicApp(debug=True)


def to_event(element: BaseElement, name: str = "message") -> str:
    """Write the element as an event, with ``data:`` at the start of every line.

    The browser ignores lines without it, and an empty line ends the event, so a text
    from a user could cut the HTML or send an event of its own.
    """
    lines = re.split(r"\r\n?|\n", element.to_html())
    return f"event: {name}\n" + "".join(f"data: {line}\n" for line in lines) + "\n"


@app.get("/")
async def index(request: Request) -> Page:
    return Page(
        H1("Server-Sent Events"),
        Quote(
            "This example shows how the server can update a page by itself.",
            source_url="https://htmx.org/extensions/sse/",
        ),
        H2("Demo"),
        div(
            # Without hx_swap, the first event replaces the element itself, because
            # HtmlPage sets the default to outerHTML, and nothing gets the next event
            div("Connecting ...", sse_swap="message", hx_swap="innerHTML"),
            hx_ext="sse",
            sse_connect=request.url_path_for(events),
        ),
        # Deferred, because htmx is at the end of the page and must be loaded first
        script(src="https://unpkg.com/htmx-ext-sse@2.2.4/sse.js", defer=True),
    )


async def count() -> AsyncIterator[str]:
    value = 0
    while True:
        yield to_event(pre(t"Count: {value}\nThis is the second line."))
        value += 1
        await asyncio.sleep(1)


@app.get("/events")
async def events() -> StreamingResponse:
    return StreamingResponse(count(), media_type="text/event-stream")
