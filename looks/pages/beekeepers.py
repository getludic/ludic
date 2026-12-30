"""The first page of Hivebook."""

from ludic import catalog as c
from ludic.html import a, b, footer, h1, h2, h3, li, main, ol, p, section, ul

from ..data import beekeepers as data

MAIL = f"mailto:{data.EMAIL}"
CALL = f"tel:{data.PHONE.replace(' ', '')}"


def price_card(price: data.Price) -> c.Card:
    includes = ul(li(x) for x in price.includes)
    figure = c.Stat(price.price, note=price.for_whom)
    if price.name == "Apiary":
        link = c.ButtonLink("Try it free", to="#", kind="primary")
        return c.Card(h3(price.name), figure, includes, link, kind="primary")
    link = c.ButtonLink("Try it free", to="#")
    if price.name == "Club":
        link = c.ButtonLink("Write to us", to=MAIL)
    return c.Card(h3(price.name), figure, includes, link)


def page() -> c.HtmlPage:
    links = {
        "What it does": "#features",
        "Prices": "#prices",
        "Questions": "#questions",
        "Contact": "#contact",
    }
    menu = c.NavBar(a(b(data.NAME), href="/"), c.Navigation(links))
    attempt = c.ButtonLink("Try it free for a season", to="#", kind="primary")
    write = c.ButtonLink("Not sure? Write to us", to="#contact")
    welcome = c.Hero(
        h1(data.CLAIM), p(data.INTRODUCTION), c.Cluster(attempt, write, gap="s")
    )
    cards = [c.Card(h3(name), p(text)) for name, text in data.FEATURES]
    features = section(
        h2("What it does for you", id="features"), c.Grid(cards, columns=3)
    )
    steps = section(h2("How it starts"), ol(li(x) for x in data.HOW_IT_STARTS))
    text, source = data.QUOTE
    start = c.Band(c.Switcher(steps, c.Quote(f"“{text}”", source_text=source)))
    prices = section(
        h2("What it costs", id="prices"),
        c.Grid(map(price_card, data.PRICES), columns=3),
    )
    answers = [section(h3(question), p(answer)) for question, answer in data.QUESTIONS]
    questions = section(
        h2("Questions we often get", id="questions"), c.Grid(answers, columns=2)
    )
    contact = c.Band(
        h2("Ask us", id="contact"),
        p(data.WHO_WE_ARE),
        c.Cluster(c.ButtonLink(data.EMAIL, to=MAIL), c.ButtonLink(data.PHONE, to=CALL)),
    )
    bottom = footer(p(f"{data.NAME}: {data.CLAIM}"))
    content = main(welcome, features, start, prices, questions, contact)
    return c.HtmlPage(menu, content, bottom, title=data.NAME, lang="en")
