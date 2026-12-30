from urllib.parse import unquote

from examples import Page

from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.headers import H1, H2
from ludic.catalog.quotes import Quote
from ludic.catalog.typography import Paragraph
from ludic.html import div, strong
from ludic.web import LudicApp, Request

app = LudicApp(debug=True)


@app.get("/")
async def index(request: Request) -> Page:
    return Page(
        H1("Browser Dialogs"),
        Quote(
            "Enter a name and confirm to send it to the server. "
            "Cancel either dialog to keep the current greeting.",
            source_url="https://htmx.org/examples/dialogs/",
        ),
        H2("Demo"),
        ButtonPrimary(
            "Change greeting",
            hx_post=request.url_for(greet).path,
            hx_prompt="Who should we greet?",
            hx_confirm="Send this name to the server?",
            hx_target="#greeting",
            hx_swap="innerHTML",
        ),
        div(Paragraph("Hello, guest!"), id="greeting", role="status"),
    )


@app.post("/greet/")
async def greet(request: Request) -> Paragraph:
    # Headers have no letters such as "ž", so htmx encodes a name with one
    name = unquote(request.headers.get("HX-Prompt", "")).strip() or "guest"
    return Paragraph(t"Hello, {strong(name)}!")
