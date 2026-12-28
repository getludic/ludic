# Absolute URLs, proxies and HTML from users

## The host in a URL

`request.url_for(...)`, `request.url`, `request.base_url` and `Endpoint.url_for(...)` contain the host from the `Host` header. Every client can send a header with a foreign domain. If a page with it is cached, or a link with it is sent by e-mail, other people follow it to that domain.

- **Links, redirects and `hx_*` attributes:** `request.url_path_for("name", id="1")`, or `.path` of the others.
- **A query:** add it after the path. `include_query_params` keeps the host.
- **Absolute URLs**, for e-mails, OAuth, sitemaps or `og:url`: take the domain from the configuration.

```python
import os
from urllib.parse import urlencode

from starlette.testclient import TestClient

from ludic.html import a, p
from ludic.web import LudicApp, Request

BASE_URL = os.environ.get("BASE_URL", "https://example.com")
app = LudicApp()


@app.get("/search")
async def search(request: Request, q: str | None = None) -> p:
    path = request.url_path_for("search")
    query = urlencode({"q": q or "", "page": 2})
    return p(
        a("Next", href=f"{path}?{query}"),
        a("Share", href=f"{BASE_URL}{path}?{query}"),
    )


def test_forged_host() -> None:
    client = TestClient(app, headers={"Host": "evil.example"})
    assert "evil.example" not in client.get("/search?q=a%26b").text
```

This test is worth having for every page with links.

## Deployment

Reject requests with a foreign host before they get to a handler:

```python
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.testclient import TestClient

from ludic.web import LudicApp

app = LudicApp(
    middleware=[
        Middleware(
            TrustedHostMiddleware, allowed_hosts=["example.com", "*.example.com"]
        )
    ]
)


def test_foreign_host() -> None:
    client = TestClient(app, headers={"Host": "evil.example"})
    assert client.get("/").status_code == 400
```

- **Behind a proxy**, let it pass on the original `Host` header, or `TrustedHostMiddleware` sees the internal name.
- `uvicorn --forwarded-allow-ips="10.0.0.5"` with the address of your proxy makes uvicorn believe its `X-Forwarded-Proto` and `X-Forwarded-For`, so the scheme and the address of the client are right. It ignores `X-Forwarded-Host`. Never use `*` if clients can reach uvicorn without the proxy.
- In Django, `ALLOWED_HOSTS` does the same as `TrustedHostMiddleware`.
- `LudicApp(debug=True)` shows the source of the code after an error. Do not use it in production.

## HTML and scripts from users

- A text is escaped, also in attributes. `Safe(...)` and `JavaScript(...)` are not, so nothing from users may be in them, not even a part. The result of `markupsafe.Markup` and `mark_safe` of Django is trusted as a child in the same way.
- To show HTML that users wrote, clean it first with a library made for that, and only then wrap it in `Safe`. With htmx 2, put it into an element with `hx_disable=True`, with htmx 4 `hx_ignore=True`, so that attributes such as `hx-get` in it do nothing.
- A URL from users can begin with `javascript:`. Escaping does not help, so allow only `http` and `https` before you write it to `href`.
- To give data to a script, write them into an attribute, such as `div(dataset={"name": name})`, and read them there in the script.
