"""The first page of Marlow's Bakery."""

from ludic import catalog as c
from ludic.html import a, address, b, br, footer, h1, h2, h3, main, p, section

from ..data import bakery as data

CALL = f"tel:{data.PHONE.replace(' ', '')}"
DAY = f"{data.TODAY:%A}"


def is_baked(item: data.Item) -> bool:
    days = ["Tuesday", "Wednesday", "Thursday", "Friday"]
    if item.days == "Tuesday to Friday":
        return DAY in days
    return item.days == "every day" or DAY in item.days


def item_row(item: data.Item) -> c.Item:
    badge = c.Badge("Baked today", kind="success")
    state = badge if is_baked(item) else c.Badge(item.days)
    note = c.Stack(item.description or None, state, gap="xxxs")
    return c.Item(item.name, note=note, side=item.price)


def goods_card(name: str, items: list[data.Item]) -> c.Card:
    return c.Card(h3(name), c.List(map(item_row, items)))


def cake_card(cake: data.Cake) -> c.Card:
    facts = {"For": cake.people, "Tell us": f"{cake.days_before} days before"}
    top = c.Cluster(h3(cake.name), b(cake.price), justify="space-between")
    return c.Card(top, p(cake.description), c.Pairs(facts))


def page() -> c.HtmlPage:
    links = {
        "What we bake": "#goods",
        "Cakes": "#cakes",
        "Opening hours": "#hours",
        "Find us": "#find",
    }
    menu = c.NavBar(a(b(data.NAME), href="/"), c.Navigation(links))
    order = c.ButtonLink("Order a cake", to="#", kind="primary")
    call = c.ButtonLink(f"Call {data.PHONE}", to=CALL)
    text = "We bake at night, so the bread is warm when we open."
    today = c.Card(
        h3(f"{data.TODAY:%A %-d %B}"),
        c.Cluster(c.Badge("Open", kind="success"), b(dict(data.HOURS)[DAY]), gap="s"),
        a("Where to park", href="#find"),
    )
    buttons = c.Cluster(order, call, gap="s")
    welcome = c.Hero(h1(data.CLAIM), p(text), buttons, side=today)
    cards = [goods_card(name, items) for name, items in data.GOODS.items()]
    goods = section(h2("What we bake", id="goods"), c.Grid(cards, columns=3))
    cakes = section(
        h2("Cakes for celebrations", id="cakes"),
        c.Grid(map(cake_card, data.CAKES), columns=2),
        c.ButtonLink("Order a cake", to="#", kind="primary"),
    )
    week = {day: b(time) if day == DAY else time for day, time in data.HOURS}
    hours = section(h2("Opening hours", id="hours"), c.Pairs(week), p(data.HOURS_NOTE))
    lines = [x for line in data.ADDRESS for x in (line, br())]
    find = section(
        h2("Find us and park", id="find"), address(*lines), p(data.HOW_TO_FIND_US)
    )
    visit = c.Switcher(hours, find)
    about = c.Band(h2(f"Baking since {data.SINCE}"), p(data.ABOUT))
    mail = a(data.EMAIL, href=f"mailto:{data.EMAIL}")
    bottom = footer(
        p(", ".join(data.ADDRESS)), p(a(data.PHONE, href=CALL), " · ", mail)
    )
    content = main(welcome, goods, cakes, visit, about)
    return c.HtmlPage(menu, content, bottom, title=data.NAME, lang="en")
