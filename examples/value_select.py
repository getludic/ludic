from examples import Page

from ludic.catalog.forms import Option, SelectField
from ludic.catalog.headers import H1, H2
from ludic.catalog.quotes import Quote
from ludic.html import div
from ludic.web import LudicApp, Request
from ludic.web.exceptions import NotFoundError

app = LudicApp(debug=True)

MAKES: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "audi": ("Audi", [("a1", "A1"), ("a4", "A4"), ("a6", "A6")]),
    "toyota": (
        "Toyota",
        [("landcruiser", "Landcruiser"), ("tacoma", "Tacoma"), ("yaris", "Yaris")],
    ),
    "bmw": ("BMW", [("325i", "325i"), ("325ix", "325ix"), ("x5", "X5")]),
}


def render_models(make: str) -> div:
    """Render the model select container for the given vehicle make."""
    if make not in MAKES:
        raise NotFoundError(f"Unknown make: {make}")
    _, models_list = MAKES[make]
    return div(
        SelectField(
            *[Option(label, value=value) for value, label in models_list],
            label="Model",
            name="model",
        ),
        id="models-container",
    )


@app.get("/")
async def index(request: Request) -> Page:
    return Page(
        H1("Value Select"),
        Quote(
            "Select a vehicle make to dynamically load its available models.",
            source_url="https://htmx.org/examples/value-select/",
        ),
        H2("Demo"),
        SelectField(
            *[
                Option(label, value=value, selected=value == "audi")
                for value, (label, _) in MAKES.items()
            ],
            label="Make",
            name="make",
            hx_get=request.url_for(models).path,
            hx_target="#models-container",
            hx_swap="outerHTML",
        ),
        render_models("audi"),
    )


@app.get("/models/")
async def models(request: Request) -> div:
    make = request.query_params.get("make", "audi")
    return render_models(make)
