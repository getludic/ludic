"""The page that Beata has open all day in the office of Harbour Street Housing."""

from datetime import datetime, timedelta

from ludic import catalog as c
from ludic.html import a, b, button, form, h2, main, p, section, span

from ..data import caretakers as data

DAYS = {"Dangerous": 0, "Urgent": 2, "Normal": 14}
OPEN = [fault for fault in data.FAULTS if fault.state != "Done"]


def get_deadline(fault: data.Fault) -> datetime:
    day = fault.reported + timedelta(days=DAYS[fault.urgency])
    return day.replace(hour=23, minute=59)


def by_deadline(faults: list[data.Fault]) -> list[data.Fault]:
    return sorted(faults, key=lambda x: (DAYS[x.urgency] > 0, get_deadline(x)))


def get_age(fault: data.Fault) -> str:
    days = (data.NOW.date() - fault.reported.date()).days
    if days == 0:
        return f"today at {fault.reported:%-H:%M}"
    return "yesterday" if days == 1 else f"{days} days ago"


def urgency_badge(fault: data.Fault) -> c.Badge:
    if fault.urgency == "Dangerous":
        return c.Badge("Dangerous", kind="danger")
    if get_deadline(fault) < data.NOW:
        return c.Badge("Too late", kind="danger")
    if fault.urgency == "Urgent":
        return c.Badge("Urgent", kind="warning")
    return c.Badge("Normal")


def caller(fault: data.Fault) -> span:
    link = a(fault.phone, href=f"tel:{fault.phone.replace(' ', '')}")
    return span(f"{fault.reported_by}, ", link)


def new_row(fault: data.Fault) -> c.Item:
    where = span(b(fault.house), f", {fault.where}, {get_age(fault)}")
    names = [
        c.Button(name, name="caretaker", value=name, size="small")
        for name in data.CARETAKERS
    ]
    give = form(c.Cluster("Give it to", *names, gap="xs"), method="post")
    note = c.Stack(where, caller(fault), give, gap="xxs")
    return c.Item(fault.what, note=note, side=urgency_badge(fault))


def get_state(fault: data.Fault) -> span:
    if fault.state == "Given to somebody":
        return span("Given to ", b(fault.caretaker))
    more = f": {fault.waiting_for}" if fault.waiting_for else ""
    return span(b(fault.caretaker), f", {fault.state.lower()}{more}")


def given_row(fault: data.Fault) -> c.Item:
    where = f"{fault.house}, {fault.where}, {get_age(fault)}"
    note = c.Stack(where, get_state(fault), gap="xxs")
    return c.Item(fault.what, note=note, side=urgency_badge(fault))


def load(name: str, work: str) -> c.Stat:
    count = sum(fault.caretaker == name for fault in OPEN)
    return c.Stat(f"{count} open", label=name, note=work)


def report_form() -> c.Form:
    field = c.Fields({}, {})
    houses = {x: x for x in data.HOUSES}
    urgency = {x: f"{x}, {soon}" for x, soon in data.URGENCY.items()}
    return c.Form(
        field("what", label="What is broken?"),
        field("house", options=houses),
        field("where", placeholder="Floor, flat"),
        field("reported_by", label="Who calls?"),
        field("phone", type="tel"),
        field("urgency", options=urgency, type="radio", label="How bad is it?"),
        button("Write it down"),
        method="post",
    )


def page() -> c.HtmlPage:
    links = {"Open": "/", "Done": "#", "Milan": "#", "Zdenka": "#", "Olu": "#"}
    now = span(b(data.NAME), f" {data.NOW:%A %-d %B, %-H:%M}")
    top = c.NavBar(now, c.Navigation(links, current="/"), invert=True)
    new = by_deadline([x for x in OPEN if x.caretaker is None])
    given = by_deadline([x for x in OPEN if x.caretaker])
    team = c.Box(c.Switcher(load(*x) for x in data.CARETAKERS.items()))
    waiting = section(h2(f"Nobody has it yet: {len(new)}"), c.List(map(new_row, new)))
    field = c.Fields({}, {})
    known = c.Form(
        field("q", type="search", label=None, placeholder="Do we know about it?"),
        method="get",
        refresh=["open"],
    )
    rows = c.List(map(given_row, given)) if given else p("We do not know about it.")
    late = sum(get_deadline(x) < data.NOW for x in given)
    work = section(
        h2(f"In work: {len(given)}, {late} too late"), known, c.Stack(rows, id="open")
    )
    report = c.Sidebar(c.Card(h2("Somebody calls"), report_form()))
    content = c.WithSidebar(section(waiting, team, work), report, side_width="21rem")
    return c.HtmlPage(
        top,
        main(content),
        title=data.NAME,
        lang="en",
        compact=True,
        htmx_version="2.0.11",
    )
