---
name: ludic-web
description: >-
  Build web apps with Ludic's web integration — Starlette-based LudicApp,
  typed Endpoint classes, and the FastAPI / Django integrations. Use this
  skill whenever the user is wiring Ludic components into HTTP handlers:
  routing requests with LudicApp, declaring async endpoints that return
  components, subclassing ludic.web.Endpoint, parsing form data with
  Parser, reading path and query parameters, returning htmx partials and
  htmx response headers, raising HTTP errors, mounting Ludic inside an
  existing FastAPI or Django app, or generating URLs from a request
  (request.url_for, request.url_path_for, Endpoint.url_for). Always trigger
  this skill on any code that generates absolute URLs from request data —
  there is a host header poisoning class of vulnerability that affects every
  Ludic web app and needs explicit guarding. Also trigger on questions about
  ludic.web.Request, LudicResponse, the Starlette/FastAPI/Django bridge, or
  htmx response patterns (HX-Trigger, HX-Redirect, HX-Push-Url headers). For
  pure component authoring without an HTTP layer, use the companion
  `ludic-components` skill.
metadata:
  type: framework-guide
  framework: ludic
  version: "1.x"
---

# Ludic Web

How to serve Ludic components over HTTP. The companion `ludic-components` skill covers writing the components. Ludic's web layer is a thin wrapper around [Starlette](https://www.starlette.io/). Components also work in FastAPI and Django via `ludic.contrib`.

Ludic 1.x needs Python 3.14+ and writes text mixed with elements as t-strings (`t"..."`). A project on Ludic 0.5.x (Python 3.12 or 3.13) uses f-strings instead; the `ludic-components` skill explains the difference.

Build the HTML that handlers return from the catalog components, as the `ludic-components` skill describes: `HtmlPage` for a whole page, `Form` with `InputField` for a form, `Table` for a table, `Stack` and the other layouts for the structure. They get their styles from the theme. Raw elements such as `form`, `input` or `table` render without styles.

## The basic shape

```python
from ludic.html import b, p
from ludic.web import LudicApp

app = LudicApp()


@app.get("/")
async def homepage() -> p:
    return p(t"Hello {b('Stranger')}!")
```

- `LudicApp` is a subclass of Starlette's `Starlette`. When a handler returns an element, the app renders it with `.to_html()` and sends it as an HTML response.
- The app does not wrap the element in a page. Return a whole document for a full page (see [Whole pages](#whole-pages)) and a fragment for an htmx swap.
- Handlers can be async or sync. Sync handlers run in a thread pool.

Run it with any ASGI server:

```bash
uvicorn web:app
```

### What a handler receives

Ludic calls the handler with keyword arguments, picked by the name and the type annotation of each parameter:

| Parameter | Value |
|---|---|
| a name of a path parameter, e.g. `id` for `"/items/{id}"` | the path parameter; path parameters are passed only when the handler takes all of them |
| `request: Request` | the request, `ludic.web.Request` (a Starlette request) |
| `data: Parser[SomeAttrs]` | the form data; `data.validate()` returns it as `SomeAttrs` |
| `form: FormData` | the raw form data |
| `params: QueryParams` | the query parameters |
| `headers: Headers` | the request headers |
| `page: str \| None` | the query parameter `page`, or its default or `None` |

`FormData`, `QueryParams` and `Headers` come from `ludic.web.datastructures`.

For a query parameter, always annotate `str | None`:

- The value is never converted, so it is a string even with `int | None`. Convert it in the handler, e.g. `int(page or 1)`, and handle invalid input.
- A missing parameter is `None`, or the default that the handler declares, e.g. `page: str | None = "1"`. Ludic 1.3 and older ignore the default. An empty one (`?q=`) is `""`.
- A parameter annotated with a plain `str` is not filled in, and the request fails if it has no default.
- For repeated parameters (`?tag=a&tag=b`), use `params: QueryParams` and `params.getlist("tag")`.

### What a handler returns

| Return value | Response |
|---|---|
| an element | HTML, status 200 |
| `(element, 201)` | HTML with this status, also an error status such as 409 |
| `(element, {"HX-Trigger": "saved"})` | HTML with these headers |
| `(element, 201, {"HX-Trigger": "saved"})` | HTML with this status and headers |
| a Starlette `Response` | sent as it is |
| a `str`, `int`, `float` or `bool` | plain text |
| `None` | an empty `204 No Content`, for which htmx leaves the page as it is |
| `None` for a `DELETE` request from htmx | an empty page with status 200, so htmx removes the target; Ludic 1.5 and older send 204 |

To answer with an error status and plain text, raise an exception from `ludic.web.exceptions`, such as `NotFoundError` (404) or `BadRequestError` (400). For a status without its own exception, pass it to `ClientError`: `raise ClientError("Name already taken", status_code=409)`. To answer with HTML, such as a form with its errors, [return the element with the status](#error-statuses-with-html).

## Endpoints as classes

For anything beyond a trivial GET, use an `Endpoint`. An endpoint is a component bound to a route:

- `@app.endpoint(path)` registers it.
- Its HTTP methods (`get`, `post`, `put`, `patch`, `delete`) are **class methods**. They receive the same arguments as a handler and usually return an instance of the endpoint.
- `render()` turns the instance into HTML, like in any component.

So one class renders the resource both inside a full page and in the htmx response that updates it.

```python
from typing import NotRequired, Self, override

from ludic.attrs import Attrs
from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.forms import Form, InputField
from ludic.html import p
from ludic.web import Endpoint, LudicApp
from ludic.web.exceptions import NotFoundError
from ludic.web.parsers import Parser

app = LudicApp()


class ItemForm(Attrs):
    name: str


class ItemAttrs(ItemForm):
    id: str
    error: NotRequired[str]


ITEMS: dict[str, ItemAttrs] = {"1": {"id": "1", "name": "Teapot"}}


@app.endpoint("/items/{id}")
class Item(Endpoint[ItemAttrs]):
    @classmethod
    async def get(cls, id: str) -> Self:
        if id not in ITEMS:
            raise NotFoundError("Item not found")
        return cls(**ITEMS[id])

    @classmethod
    async def put(cls, id: str, data: Parser[ItemForm]) -> tuple[Self, int]:
        if id not in ITEMS:
            raise NotFoundError("Item not found")
        name = data.validate()["name"]
        if any(item["name"] == name for item in ITEMS.values() if item["id"] != id):
            return cls(id=id, name=name, error="Name already taken"), 409
        ITEMS[id] = {"id": id, "name": name}
        return cls(**ITEMS[id]), 200

    @override
    def render(self) -> Form:
        return Form(
            InputField(label="Name", name="name", value=self.attrs["name"]),
            p(self.attrs.get("error", "")),
            ButtonPrimary("Save", type="submit"),
            hx_put=self.url_for(Item).path,
            hx_swap="outerHTML",
        )
```

Notes:

- `Parser[ItemForm]` reads the form data. `validate()` checks it against the `ItemForm` TypedDict and raises `ValidationError`, a `400 Bad Request`, when it does not match. Form values are strings; to convert one, annotate the key with a parser, e.g. `count: Annotated[int, int]`.
- Browsers do not submit an unticked checkbox, so its key is missing. Declare it as `NotRequired[...]` and read it with `.get("active", False)`.
- In Ludic 1.0.5, 0.5.21 and older releases, `Parser` ignores every key without `Annotated[...]`, so `validate()` fails on a plain `name: str`. On those versions, write `name: Annotated[str, str]`.
- `self.url_for(Item)` fills the path parameters from the endpoint's own attributes, so `id` does not have to be passed. Take `.path` of the result: see [Generating URLs](#generating-urls--beware-host-header-poisoning).
- `self.url_for` and `self.request` work only while the endpoint renders as part of a response, because they read the request from the render context.
- An attribute can hold your own objects: declare `people: list[Person]` and pass `cls(people=people)`, without converting them. When the key is a list of a TypedDict (`list[PersonAttrs]`, e.g. for `create_rows`), mypy rejects plain dicts such as the result of `asdict()`; write one function `person_attrs(person: Person) -> PersonAttrs` that returns `{"id": person.id, "name": person.name}`.
- `self.lazy_load(OtherEndpoint)` renders a placeholder that htmx replaces with the other endpoint's content once the page loads.

## Whole pages

The catalog's `HtmlPage`, `Head` and `Body` build a complete document. `Head` links to the CSS collected from the components, which `LudicApp` serves, and `Body(..., htmx_version=...)` adds the htmx script:

```python
from ludic.catalog.layouts import Stack
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.html import h1, p
from ludic.web import LudicApp

app = LudicApp()


@app.get("/")
async def index() -> HtmlPage:
    return HtmlPage(
        Head(title="Items"),
        Body(
            Stack(h1("Items"), p("Click an item to edit it.")),
            htmx_version="2.0.4",
        ),
        lang="en",
    )
```

`HtmlPage` adds the doctype itself and passes its attributes to the `html` element. Always set `lang` to the language of the page, because screen readers need it and there is no default. To leave out the styles or to look at just the content, see "What a page contains" in the `ludic-components` skill.

In a real app, write your own page component that returns `HtmlPage` and takes the content as children, so every handler shares the same layout.

## htmx response patterns

A handler called by htmx returns the fragment that htmx swaps into the page. Set htmx response headers (`HX-Trigger`, `HX-Redirect`, `HX-Push-Url`, ...) by returning a tuple:

```python
from ludic.attrs import Attrs
from ludic.html import li
from ludic.web import LudicApp
from ludic.web.parsers import Parser

app = LudicApp()


class TodoForm(Attrs):
    title: str


@app.post("/todos")
async def create_todo(data: Parser[TodoForm]) -> tuple[li, int, dict[str, str]]:
    todo = data.validate()
    return li(todo["title"]), 201, {"HX-Trigger": "todoCreated"}
```

`LudicResponse(element, 201, headers={...})` from `ludic.web` does the same when you need a response object, e.g. in a middleware or an exception handler.

### Error statuses with HTML

Return the element with the status, like `put` in [Endpoints as classes](#endpoints-as-classes). htmx 4 swaps such a response into the page. htmx 2 ignores 4xx and 5xx unless the page allows them:

```python
from ludic.catalog.pages import Head

Head(
    htmx_config={
        "defaultSwapStyle": "outerHTML",  # Ludic's default, which this replaces
        "responseHandling": [
            {"code": "204", "swap": False},
            {"code": "...", "swap": True},
        ],
    }
)
```

## Generating URLs — beware host header poisoning

`request.url_for(...)` and `Endpoint.url_for(...)` return an absolute URL whose scheme and host come from the HTTP `Host` header of the request (and `X-Forwarded-*` headers when proxy headers are trusted). If your app accepts requests with an untrusted `Host`, an attacker can point every absolute URL you render, including htmx attributes, redirects and links in e-mails, at their own domain.

**Mitigations:**

- **Prefer `request.url_path_for(...)`**, or the `.path` of a URL from `request.url_for(...)` / `self.url_for(...)`, for in-app links and htmx attributes. Relative paths cannot be poisoned.
- **Add a query string after the path**, because `.path` drops it: `f"{self.url_for(Items).path}?page={page}"`, not `self.url_for(Items).include_query_params(page=page)`, which is still absolute. Encode values that come from users with `urllib.parse.urlencode`. Since Ludic 1.6, the parameters of the path are quoted, so do not quote them yourself and do not put a query in them.
- **Install `starlette.middleware.trustedhost.TrustedHostMiddleware`** with an explicit `allowed_hosts` list so the app rejects requests with a forged `Host` header before any handler runs.
- **Behind a reverse proxy or CDN**, configure `ProxyHeadersMiddleware` (or an equivalent) with a trusted-proxy allowlist so `X-Forwarded-Host` / `X-Forwarded-Proto` are only honored from your own infrastructure.

```python
from ludic.html import a, button, div, p
from ludic.web import LudicApp, Request

app = LudicApp()


@app.get("/users/{user_id}", name="profile")
async def profile(user_id: str) -> p:
    return p(t"User {user_id}")


@app.get("/")
async def index(request: Request) -> div:
    return div(
        # good — relative path, can't be poisoned
        a("Profile", href=request.url_path_for("profile", user_id="42")),
        button(
            "Refresh",
            hx_get=request.url_path_for("profile", user_id="42"),
            hx_target="#profile",
        ),
        # avoid for in-app links — host comes from the request
        a("Profile", href=str(request.url_for("profile", user_id="42"))),
    )
```

Both methods also accept the handler instead of a route name, a function or a class, e.g. `request.url_path_for(profile, user_id="42")`. Prefer it: since Ludic 1.6 it always leads to this very handler, also in a mounted app, while a name leads to the first route that has it.

If you genuinely need an absolute URL (outbound email links, OAuth redirect URIs, sitemap entries, OpenGraph tags), **don't derive it from the request at all** — read it from configuration you control. For example, a `BASE_URL` env var validated at startup.

### A minimal hardened setup

```python
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from ludic.web import LudicApp

middleware = [
    # Behind a known proxy/CDN only — set trusted_hosts to your proxy's IP range
    Middleware(ProxyHeadersMiddleware, trusted_hosts=["127.0.0.1"]),
    # Reject any request whose Host header isn't one of yours
    Middleware(TrustedHostMiddleware, allowed_hosts=["example.com", "*.example.com"]),
]

app = LudicApp(middleware=middleware)
```

Order matters: `ProxyHeadersMiddleware` first rewrites the client and host from `X-Forwarded-*`, then `TrustedHostMiddleware` checks the result.

## Modules at a glance

- `ludic.web` — `LudicApp`, `Endpoint`, `Request`, `LudicResponse`.
- `ludic.web.parsers` — `Parser[TAttrs]` for a form, `ListParser[TAttrs]` for a form editing many rows at once (field names like `name:id:1`), `ValidationError`.
- `ludic.web.datastructures` — `FormData`, `QueryParams`, `Headers`, `URL`, `URLPath`.
- `ludic.web.exceptions` — `ClientError` (4xx), `ServerError` (5xx) and `BadRequestError`, `UnauthorizedError`, `ForbiddenError`, `NotFoundError`, ...
- `ludic.web.routing` — `Route`, `Mount` and `Router`, for declaring routes without the decorators.

## FastAPI integration

```python
from fastapi import FastAPI

from ludic.contrib.fastapi import LudicRoute
from ludic.html import p

app = FastAPI()
app.router.route_class = LudicRoute  # renders returned elements as HTML


@app.get("/")
async def home() -> p:
    return p("Hello from FastAPI + Ludic")
```

Handlers return the same pages, fragments and tuples with a status or headers as in a `LudicApp`. In Ludic 1.5.2 and older, return `LudicResponse(element, 409)` from `ludic.contrib.fastapi` instead of a tuple. The `[fastapi]` extra installs the dependency: `pip install "ludic[fastapi]"`. `Request.url_for(...)` has the same host header problem here.

## Django integration

Wrap the element in Ludic's `LudicResponse` for Django:

```python
from django.http import HttpRequest

from ludic.contrib.django import LudicResponse
from ludic.html import p


def index(request: HttpRequest) -> LudicResponse:
    return LudicResponse(p("Hello, World!"))
```

The `[django]` extra: `pip install "ludic[django]"`. Django resolves URLs itself, so the host header guard is its `ALLOWED_HOSTS` setting and (when proxied) `USE_X_FORWARDED_HOST` / `SECURE_PROXY_SSL_HEADER`.

## Endpoint testing

```python
from starlette.testclient import TestClient

from ludic.html import p
from ludic.web import LudicApp

app = LudicApp()


@app.get("/")
async def homepage() -> p:
    return p("Hello")


def test_homepage() -> None:
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert response.text == "<p>Hello</p>"
```

## Check your work

Run mypy with the Ludic plugin after changing endpoints; the `ludic-components` skill describes the setup. It checks the attributes passed to an endpoint, including `cls(...)` in the class methods, and the elements returned by handlers. In Ludic 1.3 and older the plugin does not check the attributes of endpoints.

## When in doubt

- The [Ludic web framework docs](https://getludic.dev/docs/web-framework) cover routing, parsers, and responses.
- The [examples folder](https://github.com/getludic/ludic/tree/main/examples) has runnable htmx apps: click-to-edit, infinite scroll, lazy loading, bulk update, FastAPI.
- Starlette's docs apply to everything `LudicApp` doesn't override — middleware, lifespan, exception handlers all behave normally.
