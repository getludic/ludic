# URLs with a domain, and proxies

`request.url_for(...)`, `request.url`, `request.base_url` and `Endpoint.url_for(...)` contain the host from the `Host` header. Every client can send a foreign domain there. If a page with it is cached, or a link with it is sent by e-mail, other people follow it to that domain.

- **Links, redirects and `hx_*` attributes** need no domain: `request.url_path_for(handler, id=1)`, or `.path` of the others. `include_query_params` keeps the host, so add a query as text.
- **E-mails, OAuth, sitemaps or `og:url`** need one. Take it from the configuration:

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
    query = urlencode({"q": q or "", "page": 2})
    path = f"{request.url_path_for(search)}?{query}"
    return p(a("Next", href=path), a("Share", href=f"{BASE_URL}{path}"))


def test_forged_host() -> None:
    client = TestClient(app, headers={"Host": "evil.example"})
    assert "evil.example" not in client.get("/search?q=a%26b").text
```

## Deployment

Reject requests with a foreign host before they get to a handler:

```python
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.testclient import TestClient

from ludic.web import LudicApp

HOSTS = ["example.com", "*.example.com"]
app = LudicApp(middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=HOSTS)])


def test_foreign_host() -> None:
    client = TestClient(app, headers={"Host": "evil.example"})
    assert client.get("/").status_code == 400
```

- **Behind a proxy**, let it pass on the original `Host` header, or `TrustedHostMiddleware` sees the internal name.
- `uvicorn --forwarded-allow-ips="10.0.0.5"` with the address of your proxy makes uvicorn believe its `X-Forwarded-Proto` and `X-Forwarded-For`, so the scheme and the address of the client are right. It ignores `X-Forwarded-Host`. Never use `*` if clients can reach uvicorn without the proxy.
- In Django, `ALLOWED_HOSTS` does the same as `TrustedHostMiddleware`.
- `LudicApp(debug=True)` shows the source of the code after an error. Do not use it in production.
