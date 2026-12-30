"""The reception of the Northwall Climbing Hall: who comes today."""

from ludic import catalog as c
from ludic.html import b, form, main, span

from ..data import climbing as data

VIEWS = {"waiting": "Still to come", "here": "Here", "all": "Everyone"}


def fits(visitor: data.Visitor, view: str) -> bool:
    return view == "all" or (view == "here") == bool(visitor.checked_in)


def visitor_row(visitor: data.Visitor) -> c.Item:
    late = not visitor.checked_in and visitor.time < data.NOW
    facts = c.Cluster(
        span(b(visitor.time), " ", visitor.comes_for),
        c.Badge("Paid", kind="success")
        if visitor.paid
        else c.Badge("Not paid", kind="danger"),
        c.Badge("Late", kind="warning") if late else None,
        [c.Badge(f"Lend: {x}") for x in visitor.borrows],
        gap="xs",
    )
    warning = c.Message(visitor.note, kind="warning") if visitor.note else None
    action = (
        c.Button("Undo") if visitor.checked_in else c.Button("Check in", kind="primary")
    )
    check = form(action, method="post")
    return c.Item(visitor.name, note=c.Stack(facts, warning, gap="xxs"), side=check)


def page() -> c.HtmlPage:
    view = "waiting"
    links = {"Check-in": "/", "Courses": "/courses"}
    now = span(b(data.NAME), f" {data.TODAY}, {data.NOW}")
    menu = c.Navigation(links, current="/")
    top = c.NavBar(now, menu, invert=True)
    field = c.Fields({"view": view})
    counts = {name: sum(fits(x, name) for x in data.VISITORS) for name in VIEWS}
    views = [
        c.ButtonLink(
            f"{text} {counts[name]}",
            to="#",
            kind="primary" if name == view else None,
        )
        for name, text in VIEWS.items()
    ]
    found = [visitor_row(x) for x in data.VISITORS if fits(x, view)]
    search = c.Form(
        field("q", label="Name", type="search", autofocus=True),
        field("view", type="hidden"),
        method="get",
        refresh=["people"],
    )
    people = c.List(*found, id="people")
    return c.HtmlPage(
        top,
        main(search, c.Cluster(views, gap="xs"), people),
        title=data.NAME,
        lang="en",
        compact=True,
        htmx_version="2.0.11",
    )
