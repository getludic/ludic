# Send the styles only once

`Head` contains the styles of all imported components.

**In a `LudicApp`**, a page links to them by itself, and the application serves them under `/_ludic/styles/`. A middleware that checks the login must let this path through. `LudicApp(link_styles=False)` keeps them in the page.

**In FastAPI, Django and others**, they are in every page. To link to them, serve them and set `styles_url`:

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

`Head(load_styles=False)` leaves out all styles, for a page with its own stylesheet. The catalog has no look then.
