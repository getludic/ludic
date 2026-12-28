# Ludic in FastAPI and Django

Pages, components and htmx fragments are the same as in a `LudicApp`. Only the handlers and the styles differ.

## FastAPI

`pip install "ludic[fastapi]"`

```python
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from ludic.contrib.fastapi import LudicRoute
from ludic.html import a, p

app = FastAPI()
app.router.route_class = LudicRoute


@app.get("/")
async def index(request: Request) -> a:
    return a("New", href=request.url_for("create").path, hx_post="/items")


@app.post("/items")
async def create() -> tuple[p, int, dict[str, str]]:
    return p("Created"), 201, {"HX-Trigger": "created"}


def test_create() -> None:
    client = TestClient(app)
    assert client.get("/").text == '<a href="/items" hx-post="/items">New</a>'
    assert client.post("/items").status_code == 201
```

- Every `APIRouter` needs it as well: `APIRouter(route_class=LudicRoute)`.
- A handler returns an element, `(element, status)`, `(element, headers)` or `(element, status, headers)`. Everything else is JSON, as usual in FastAPI.
- Parameters, forms and errors work as in FastAPI. `Parser` and `Endpoint` work only in a `LudicApp`.
- Take only `.path` of `request.url_for(...)`, because the host in it comes from the client.

## Django

`pip install "ludic[django]"`

```python
from django.http import HttpRequest

from ludic.contrib.django import LudicResponse
from ludic.html import p


def index(request: HttpRequest) -> LudicResponse:
    return LudicResponse(p("Hello"), status=200)
```

- `LudicResponse` takes the same arguments as `HttpResponse`. Always use it for elements.
- URLs come from `django.urls.reverse`, which returns only the path.
- A form with the method `post` needs the token of Django: `input(type="hidden", name="csrfmiddlewaretoken", value=get_token(request))` with `get_token` from `django.middleware.csrf`. For htmx, set `hx_headers={"X-CSRFToken": get_token(request)}` on a parent of the elements.
- `{{ element }}` in a template of Django or Jinja2 renders the element. Do that only between tags. Inside of an attribute, write `{{ element|force_escape }}`, in Jinja2 `{{ element|forceescape }}`.

## The styles

`Head` writes the styles of all imported components into every page. To send them only once, serve them and set `styles_url`:

```python
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.contrib.fastapi import LudicRoute
from ludic.styles import format_styles, from_loaded
from ludic.styles.themes import DarkTheme, LightTheme

app = FastAPI()
app.router.route_class = LudicRoute
THEMES = {"light": LightTheme(), "dark": DarkTheme()}


@app.get("/styles.css")
def styles(theme: str = "light") -> Response:
    loaded = from_loaded(cache=True, theme=THEMES.get(theme))
    headers = {"Cache-Control": "max-age=3600"}
    return Response(format_styles(loaded), media_type="text/css", headers=headers)


@app.get("/")
def index() -> HtmlPage:
    return HtmlPage(
        Head(
            title="Home",
            styles_url="/styles.css",
            theme=THEMES["light"],
            dark_theme=THEMES["dark"],
        ),
        Body("Hello"),
        lang="en",
    )


def test_styles() -> None:
    client = TestClient(app)
    assert 'href="/styles.css?theme=dark' in client.get("/").text
    assert ".btn" not in client.get("/").text
    assert client.get("/styles.css?theme=dark").status_code == 200
```

`THEMES` must have every theme of the pages under its `name`. The URL contains a hash of the styles, so browsers load them again after a change.
