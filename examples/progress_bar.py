"""One shared demo report per server process. Restarting the server resets it."""

from asyncio import sleep
from dataclasses import dataclass

from examples import Page
from starlette.background import BackgroundTask

from ludic.catalog.headers import H1, H2
from ludic.catalog.quotes import Quote
from ludic.html import button, div, p, progress
from ludic.web import LudicApp, LudicResponse

app = LudicApp(debug=True)
BATCHES = ((5, 3), (2, 4), (3, 1), (6, 2))


@dataclass
class Report:
    completed: int = 0
    units: int = 0

    async def run(self) -> None:
        for quantities in BATCHES:
            await sleep(1)  # Simulate waiting for a page of sales.
            self.units += sum(quantities)
            self.completed += 1


report: Report | None = None


def panel() -> div:
    if report is not None and report.completed < len(BATCHES):
        return div(
            p(t"Processed {report.completed} of {len(BATCHES)} batches", role="status"),
            progress(
                value=report.completed, max=len(BATCHES), aria_label="Sales batches"
            ),
            hx_get="/job",
            # Each response schedules just the next request, so an error stops them.
            hx_trigger="load delay:600ms",
            hx_swap="outerHTML",
        )

    # Replacing the polling element with this fragment stops the requests.
    return div(
        p(t"Units sold: {report.units}" if report else "Ready", role="status"),
        button(
            "Run again" if report else "Start report",
            hx_post="/start",
            hx_target="closest div",
            hx_swap="outerHTML",
        ),
    )


@app.get("/")
async def index() -> Page:
    return Page(
        H1("Progress Bar"),
        Quote(
            "Start a report with a POST. Poll its progress with a read-only GET.",
            source_url="https://htmx.org/examples/progress-bar/",
        ),
        H2("Demo"),
        panel(),
    )


@app.post("/start")
async def start() -> LudicResponse:
    global report
    if report is not None and report.completed < len(BATCHES):
        return LudicResponse(panel())
    report = Report()
    return LudicResponse(panel(), background=BackgroundTask(report.run))


@app.get("/job")
async def status() -> div:
    return panel()
