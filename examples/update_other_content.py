"""One shared, fixed report for a local demo.

Request May's report, then run python -m examples.update_other_content from
the same directory. You can stop the server while the worker runs. Reopen
the page or check the report. Remove .ludic-may-restock after the demo.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from examples import Page

from ludic.catalog.headers import H1, H2
from ludic.catalog.quotes import Quote
from ludic.elements import Blank
from ludic.html import button, code, p
from ludic.web import LudicApp

app = LudicApp(debug=True)
REPORT = Path(".ludic-may-restock")
MAY_STOCK = (3, 8, 5, 14)


def work() -> None:
    # One directory represents one request for this unchanging stock count.
    result = REPORT / "units"
    if not REPORT.is_dir() or result.exists():
        return
    units = sum(max(10 - count, 0) for count in MAY_STOCK)
    # Publish a complete answer even if the page refreshes during the write.
    with TemporaryDirectory(dir=REPORT) as folder:
        draft = Path(folder) / "units"
        draft.write_text(str(units), encoding="utf-8")
        draft.replace(result)


def parts(*, update: bool) -> tuple[button, p]:
    result = REPORT / "units"
    if REPORT.is_dir():
        action = button("Check report", hx_get="/may", hx_swap="outerHTML")
        message = t"Waiting for the worker"
        if result.is_file():
            units = int(result.read_text(encoding="utf-8"))
            message = t"Order {units} units"
    else:
        action = button("Request report", hx_post="/may", hx_swap="outerHTML")
        message = t"No report yet"
    # The button replaces itself. The other fragment travels to its matching id.
    return action, p(
        message, id="summary", role="status", hx_swap_oob="true" if update else None
    )


@app.get("/")
def index() -> Page:
    action, summary = parts(update=False)
    counts = ", ".join(map(str, MAY_STOCK))
    return Page(
        H1("Updating Other Content"),
        Quote(
            "Replace a button and update a separate summary in one response.",
            source_url="https://htmx.org/examples/update-other-content/#oob",
        ),
        H2("May restock"),
        summary,
        p(t"The stock counts are {counts}. Bring each item up to ten units."),
        p(
            "After requesting the report, run ",
            code("python -m examples.update_other_content"),
            " in a second terminal in the same directory.",
        ),
        action,
    )


@app.post("/may")
def request_report() -> Blank[button | p]:
    REPORT.mkdir(exist_ok=True)
    return check_report()


@app.get("/may")
def check_report() -> Blank[button | p]:
    return Blank(*parts(update=True))


if __name__ == "__main__":
    work()
