# Server-Sent Events

Ludic supports [Server-Sent Events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
through Starlette. A handler can return any Starlette `Response`, including a
`StreamingResponse`, and Ludic elements can be rendered into the events with
`to_html()`. No extra Ludic plugin is needed.

With htmx 2, use the [SSE extension](https://htmx.org/extensions/sse/) instead of
the removed `hx-sse` attribute. Ludic exposes `hx_ext`, `sse_connect`, `sse_swap`
and `sse_send` as typed attributes on every HTML element. The old `hx_sse`
attribute is still available for htmx 1.

## Example

This app streams a counter once per second without any dependency beyond Ludic
and uvicorn:

```python
import asyncio
from collections.abc import AsyncIterator

from ludic.html import body, div, head, html, script, title
from ludic.web import LudicApp
from starlette.responses import StreamingResponse

app = LudicApp()


@app.get("/")
async def index() -> html:
    return html(
        head(
            title("SSE Counter"),
            script(src="https://unpkg.com/htmx.org@2.0.4"),
            script(src="https://unpkg.com/htmx-ext-sse@2/sse.js"),
        ),
        body(
            div(
                div(sse_swap="message"),
                hx_ext="sse",
                sse_connect="/events",
            )
        ),
    )


async def count() -> AsyncIterator[str]:
    value = 0
    while True:
        yield f"event: message\ndata: {div(t'Count: {value}').to_html()}\n\n"
        value += 1
        await asyncio.sleep(1)


@app.get("/events")
async def events() -> StreamingResponse:
    return StreamingResponse(count(), media_type="text/event-stream")
```

Each event starts with `event: message`, followed by a `data:` line containing
the HTML to swap, and ends with a blank line. The `sse_swap="message"` element
is replaced with the content of every event named `message`.

## Using `sse-starlette`

[sse-starlette](https://github.com/sysid/sse-starlette) formats events for you
and adds a keep-alive ping. Its `EventSourceResponse` is a Starlette response,
so Ludic handlers can return it directly:

```python
from sse_starlette.sse import EventSourceResponse, ServerSentEvent

@app.get("/events")
async def events() -> EventSourceResponse:
    async def stream() -> AsyncIterator[ServerSentEvent]:
        value = 0
        while True:
            yield ServerSentEvent(
                event="message",
                data=div(t"Count: {value}").to_html(),
            )
            value += 1
            await asyncio.sleep(1)

    return EventSourceResponse(stream())
```

The page side stays the same as in the first example.
