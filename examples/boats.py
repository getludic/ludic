# /// script
# requires-python = ">=3.14"
# dependencies = ["ludic[full]>=1.7"]
# ///
"""The boats of Ida, a whole application in one file."""

import uvicorn

from ludic import catalog as c
from ludic.html import button, footer, h1, main, p, section
from ludic.styles.themes import Colors, LightTheme, set_default_theme
from ludic.web import LudicApp, Request

app = LudicApp()
set_default_theme(LightTheme(look="poster", colors=Colors(primary="#0b5c80")))

BOATS = {"Rowing boat": 9, "Canoe": 12, "Raft with a grill": 40}
TIMES = {"1": "One hour", "2": "Two hours", "4": "Half a day"}


@app.get("/")
def index(request: Request, hours: int = 1) -> c.HtmlPage:
    field = c.Fields(request.query_params)
    form = c.Form(
        field("hours", label="How long?", type="radio", options=TIMES, value=1),
        button("Show the prices"),
        method="get",
        refresh=["boats"],
    )
    boats = [
        c.Card(c.Stat(f"€{price * hours}", label=name)) for name, price in BOATS.items()
    ]
    return c.HtmlPage(
        main(
            c.Hero(
                h1("Ida's boats"),
                p("On the lake in five minutes."),
                side=c.Card(form),
            ),
            section(c.Switcher(boats, id="boats")),
        ),
        footer(p("The red hut at the north pier, open from 9 to 20")),
        title="Ida's boats",
        lang="en",
        htmx_version="2.0.11",
    )


if __name__ == "__main__":
    uvicorn.run(app)
