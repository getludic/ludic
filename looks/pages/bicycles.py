"""The first page of Two Spokes, who repair bicycles."""

from collections import Counter
from datetime import date, timedelta

from ludic import catalog as c
from ludic.html import (
    a,
    address,
    b,
    br,
    button,
    details,
    footer,
    h1,
    h2,
    li,
    main,
    p,
    section,
    small,
    span,
    summary,
    th,
    ul,
)

from ..data import bicycles as data

CALL = f"tel:{data.PHONE.replace(' ', '')}"
HOURS = dict(data.HOURS)
TAKEN = Counter(booking.day for booking in data.BOOKINGS)


def get_free(day: date) -> int:
    is_open = HOURS[f"{day:%A}"] != "closed"
    return data.PLACES_A_DAY - TAKEN[day] if is_open else 0


def get_free_days(count: int) -> list[date]:
    days = [data.TODAY + timedelta(days=x) for x in range(1, 30)]
    return [day for day in days if get_free(day)][:count]


def repair_row(repair: data.Repair) -> c.TableRow:
    what = span(b(repair.name), br(), small(repair.includes))
    return c.TableRow(what, repair.price, repair.takes)


def price_table() -> c.Table:
    rows: list[c.TableRow] = []
    for name, repairs in data.REPAIRS.items():
        rows.append(c.TableRow(th(name, colspan=3, scope="rowgroup")))
        rows.extend(map(repair_row, repairs))
    return c.Table(c.TableHead("What we do", "Price", "Takes"), *rows)


def sign(noise: str, reason: str, advice: str) -> details:
    return details(summary(noise), p(b(reason), ". ", advice))


def booking_form() -> c.Form:
    field = c.Fields({}, {})
    days = {
        f"{day}": f"{day:%A %-d %B}, {get_free(day)} places free"
        for day in get_free_days(4)
    }
    return c.Form(
        field("problem", type="textarea", label="What is wrong?", rows=3),
        field("day", options=days, type="radio", label="When do you bring it?"),
        field("name", label="Your name", autocomplete="name"),
        field("contact", label="Your phone or e-mail"),
        button("Tell us you are coming"),
        method="post",
    )


def page() -> c.HtmlPage:
    links = {"Prices": "#prices", "What is wrong?": "#signs", "Winter": "#winter"}
    menu = c.NavBar(a(b(data.NAME), href="#"), c.Navigation(links))
    book = c.ButtonLink("Bring your bicycle", to="#book", kind="primary")
    buttons = c.Cluster(book, c.ButtonLink("What it costs", to="#prices"), gap="s")
    first = get_free_days(1)[0]
    puncture = data.REPAIRS["Wheels and tyres"][0]
    today = c.Card(
        c.Stat(f"{first:%A %-d %B}", label="The next free day"),
        c.Pairs(
            {"Open today": HOURS[f"{data.TODAY:%A}"], puncture.name: puncture.price}
        ),
        a(f"Call {data.PHONE}", href=CALL),
    )
    welcome = c.Hero(h1(data.CLAIM), p(data.HONEST), buttons, side=today)
    prices = section(
        h2("What it costs and how long it takes", id="prices"), price_table()
    )
    signs = section(
        h2("Find out at home what is wrong", id="signs"),
        *(sign(*x) for x in data.SIGNS),
    )
    offer = data.WINTER
    price = c.Stat(
        offer.price, label=offer.months, note=f"instead of {offer.instead_of}"
    )
    text = section(h2(offer.name, id="winter"), ul(li(x) for x in offer.includes))
    winter = c.Band(c.WithSidebar(text, c.Sidebar(price)), invert=True)
    coming = section(h2("Tell us you are coming", id="book"), booking_form())
    week = {day: b(x) if day == f"{data.TODAY:%A}" else x for day, x in data.HOURS}
    hours = section(h2("Opening hours"), c.Pairs(week))
    lines = [x for line in data.ADDRESS for x in (line, br())]
    find = section(h2("Find us"), address(*lines), p(data.HOW_TO_FIND_US))
    about = c.Band(h2("Who we are"), p(data.ABOUT))
    mail = a(data.EMAIL, href=f"mailto:{data.EMAIL}")
    bottom = footer(p(", ".join(data.ADDRESS)), p(mail))
    visit = c.Switcher(hours, find)
    content = main(welcome, prices, signs, winter, coming, visit, about)
    return c.HtmlPage(menu, content, bottom, title=data.NAME, lang="en")
