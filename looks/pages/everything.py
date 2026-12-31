"""Every component and every plain element, to find what a look breaks.

What stands on different backgrounds is on the page, on both kinds of bands, in a card
and in a sidebar.
"""

from collections.abc import Iterator
from typing import Any

from ludic import catalog as c
from ludic import svg
from ludic.catalog.shared import ButtonKind, Kind
from ludic.html import (
    a,
    abbr,
    address,
    article,
    aside,
    b,
    blockquote,
    br,
    button,
    caption,
    cite,
    code,
    dd,
    del_,
    details,
    dfn,
    dl,
    dt,
    em,
    fieldset,
    figcaption,
    figure,
    footer,
    form,
    h1,
    h2,
    h3,
    h4,
    h5,
    h6,
    header,
    hgroup,
    hr,
    img,
    input,
    ins,
    kbd,
    label,
    legend,
    li,
    main,
    mark,
    meter,
    nav,
    ol,
    optgroup,
    option,
    output,
    p,
    pre,
    progress,
    q,
    s,
    samp,
    section,
    select,
    small,
    span,
    strong,
    sub,
    summary,
    sup,
    table,
    tbody,
    td,
    textarea,
    tfoot,
    th,
    thead,
    time,
    tr,
    u,
    ul,
    var,
)

KINDS: tuple[Kind, ...] = ("info", "success", "warning", "danger")
BUTTONS: tuple[ButtonKind, ...] = ("primary", "secondary", *KINDS)
TEXT = "A longer text shows how wide the lines are and how much space is between them. "
PICTURE = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 300'"
    "%3E%3Crect width='400' height='300' fill='%23b8a48c'/%3E%3Ccircle cx='200' "
    "cy='150' r='90' fill='%23e9dcc8'/%3E%3C/svg%3E"
)


def picture() -> img:
    return img(src=PICTURE, alt="A plate on a table")


def buttons() -> Iterator[Any]:
    kinds = [c.Button(x.capitalize(), kind=x) for x in BUTTONS]
    yield c.Cluster(c.Button("Plain"), *kinds, gap="xs")
    links = [c.ButtonLink(x.capitalize(), to="#", kind=x) for x in BUTTONS]
    yield c.Cluster(c.ButtonLink("Link", to="#"), *links, gap="xs")
    yield c.Cluster(
        c.Button("Small", size="small"),
        c.Button("Small", size="small", kind="primary"),
        c.Button("Large", size="large"),
        c.Button("Large", size="large", kind="primary"),
        c.Button("Disabled", disabled=True),
        c.Button("Disabled", disabled=True, kind="primary"),
        gap="xs",
    )


def small_parts() -> Iterator[Any]:
    """What stands on all backgrounds."""
    yield h3("A heading of the third level")
    yield p(TEXT, a("A link", href="#"), " and ", code("code"), ", ", mark("mark"), ".")
    yield from buttons()
    badges = [c.Badge(x.capitalize(), kind=x) for x in KINDS]
    yield c.Cluster(c.Badge("Plain"), *badges, gap="xs")
    yield c.Stat("1,240", label="Orders", note="5 % more than last week")
    yield c.Pairs({"Price": "€120", "Place": "In the old mill"})
    yield ul(li("One"), li("Two"))
    yield c.List(
        c.Item("Dark rye", note="Pure rye, stays fresh for a week", side="€5.40"),
        c.Item("Baguette", side=c.Badge("Sold out", kind="danger")),
    )
    yield c.Quote("Simple is better than complex.", source_text="Tim Peters")
    yield c.Message("A short message.", kind="info")
    yield input(aria_label="A field", placeholder="A placeholder")


def texts() -> section:
    return section(
        h2("Headings and texts"),
        h1("A heading of the first level"),
        p(TEXT * 3),
        h2("A heading of the second level"),
        p(TEXT * 2),
        h3("A heading of the third level"),
        p(
            *(strong("strong"), ", ", em("em"), ", ", b("b"), ", ", small("small")),
            *(", ", del_("del"), ", ", ins("ins"), ", ", s("s"), ", ", kbd("Ctrl")),
            *(", ", samp("samp"), ", ", var("x"), sup("2"), ", H", sub("2"), "O, "),
            *(abbr("HTML", title="HyperText Markup Language"), ", ", q("q"), ", "),
            *(cite("cite"), ", ", time("10 September"), ", ", mark("mark"), ", "),
            *(dfn("dfn"), ", ", u("u"), ", ", output("output"), "."),
        ),
        h4("A heading of the fourth level"),
        address("14 Mill Lane", br(), "Alderbrook"),
        h5("A heading of the fifth level"),
        blockquote("A quote without a component. ", TEXT),
        h6("A heading of the sixth level"),
        hr(),
        pre("def add(a, b):\n    return a + b"),
        c.CodeBlock("def add(a, b):\n    return a + b", language="python"),
        figure(picture(), figcaption("A picture with its text")),
    )


def rows() -> c.List:
    small_button = c.Button("Check in", kind="primary")
    warning = c.Message("Owes €14 from last week", kind="warning")
    lines = c.Stack("16:00 Climbing", warning, gap="xxs")
    return c.List(
        c.Item("Only a name"),
        c.Item("With a price", side="€5.40"),
        c.Item("With a note", note=TEXT * 2),
        c.Item("With a badge", note=TEXT, side=c.Badge("Paid", kind="success")),
        c.Item("With a button", note=lines, side=small_button),
        c.Item(a("A link as the name", href="#"), note="A note", side="€12"),
    )


def lists() -> section:
    deep = ul(li("One"), li("Two", ul(li("Two and a half"))), li("Three"))
    steps = ol(li("Put it into your phone."), li("Go to your bees."), li(TEXT * 2))
    terms = dl(dt("Price"), dd("€120"), dt("Place"), dd("In the old mill"))
    question = details(summary("Does it work when it snows?"), p(TEXT))
    shown = details(summary("An open question"), p(TEXT), open=True)
    return section(
        h2("Lists"),
        c.Switcher(deep, steps, terms),
        c.Switcher(c.List("One", "Two"), c.NumberedList("One", "Two")),
        rows(),
        c.NumberedList(c.Item("The first", note="A note", side="8:00")),
        question,
        shown,
    )


def tables() -> section:
    rows = [
        {"Name": "Ann Lee", "Course": "First bowl", "State": badge, "Euros": 1240}
        for badge in (c.Badge("Paid", kind="success"), c.Badge("Open", kind="danger"))
    ]
    order = {"Name": "name", "Euros": "euros"}
    head = thead(tr(th("Month"), th("School"), th("Fire station")))
    body = tbody(tr(td("May"), td("8,930"), td("5,230")) for _ in range(2))
    foot = tfoot(tr(th("Together"), td("17,860"), td("10,460")))
    return section(
        h2("Tables"),
        c.Table(rows, sort=order, url="/?sort=name"),
        c.Pagination(page=3, pages=12, url="/"),
        c.Table([], empty="No orders."),
        table(caption("A plain table"), head, body, foot),
    )


def fields() -> section:
    errors = {"wrong": "Enter a date."}
    field = c.Fields({"wrong": "soon", "chosen": "s", "agreed": True}, errors)
    sizes = {"s": "Small", "l": "Large"}
    catalog = c.Form(
        field("name", placeholder="Ann Lee"),
        field("wrong", type="text"),
        field("chosen", options=sizes),
        field("way", options=sizes, type="radio"),
        field("note", type="textarea", rows=3),
        field("agreed", type="checkbox"),
        field("other", type="checkbox"),
        field("day", type="date"),
        field("number", type="number", value=1),
        field("file", type="file"),
        field("amount", type="range"),
        field("fixed", value="You cannot change it", disabled=True),
        c.Cluster(button("Save"), c.Button("Cancel", type="button"), gap="xs"),
    )
    plain = form(
        fieldset(
            legend("A plain fieldset"),
            label("Name", for_="plain-name"),
            input(id="plain-name", name="plain-name"),
            label(input(type="checkbox", name="gift"), " It is a gift"),
            label(input(type="radio", name="color", checked=True), " Red"),
            label(input(type="radio", name="color"), " Blue"),
        ),
        label("City", for_="city"),
        select(
            optgroup(option("Prague"), option("Brno"), label="Czechia"),
            id="city",
            name="city",
        ),
        label("Text", for_="text"),
        textarea("Some text", id="text", name="text"),
        button("Send"),
        button("Never mind", type="button"),
        button("Disabled", disabled=True),
    )
    search = form(input(name="q", type="search", aria_label="Search"), button("Search"))
    return section(h2("Forms"), search, c.Switcher(catalog, plain))


def messages() -> section:
    titled = [
        c.Message(c.Title(x.capitalize()), TEXT, a("A link", href="#"), kind=x)
        for x in KINDS
    ]
    short = [c.Message(TEXT, kind=x) for x in KINDS]
    waiting = progress(value=0.6, aria_label="Upload")
    level = meter(value=0.6, aria_label="Battery")
    return section(
        h2("Messages and states"),
        c.Message("A message without a kind."),
        *titled,
        *short,
        c.Cluster(waiting, level, c.Loading()),
        c.LazyLoader(load_url="/report"),
    )


def cards() -> section:
    kinds = [c.Card(h3(x.capitalize()), p(TEXT), kind=x) for x in BUTTONS]
    price = c.Card(
        *(h3("Apiary"), c.Stat("€29 a year"), ul(li("One phone"), li("Honey"))),
        c.ButtonLink("Try it", to="#", kind="primary"),
        kind="primary",
    )
    pictured = c.Card(c.Frame(picture()), h3("With a picture"), p("€12"), to="#")
    return section(
        h2("Cards and boxes"),
        c.Grid(
            c.Card(h3("A card"), p(TEXT), c.Button("At the end")),
            price,
            pictured,
            *kinds,
            columns=3,
        ),
        c.Switcher(
            c.Box(h3("A box"), p(TEXT)),
            c.Box(h3("A dark box"), p(TEXT, a("A link", href="#")), invert=True),
            c.Box(h3("Without a frame"), p(TEXT), transparent=True),
        ),
        c.Reel(
            *(c.Card(h3(f"Bicycle {x}"), p("€240")) for x in range(1, 9)),
            item_width="14rem",
            aria_label="Bicycles",
        ),
    )


def menus() -> section:
    part = c.NavSection(c.NavHeader("Orders"), c.NavItem("New", to="/new"))
    home, team = c.NavItem("Home", to="/"), c.NavItem("Team", to="/team")
    menu = c.Navigation(home, team, part, current="/")
    contents = c.TableOfContents(
        h2("Prices", id="prices"), h2("Winter", id="winter"), label="On this page"
    )
    plain = nav(
        ul(li(a("Orders", href="#", aria_current="page")), li(a("X", href="#")))
    )
    icon = c.WithIcon(c.Icon(src=PICTURE, alt=""), "Delivery in two days")
    return section(
        h2("Menus, tabs and icons"),
        c.Switcher(menu, contents, plain),
        c.Tabs({"First": p(TEXT), "Second": p("Another text")}),
        icon,
        c.ColorSchemeToggle(),
        c.Paragraph(
            "A paragraph with ", c.Link("a link", to="#"), " and ", c.Code("x")
        ),
        c.H2("With a link to it", anchor=True),
    )


def drawing() -> svg.svg:
    color = "var(--ludic-colors-primary)"
    heights = enumerate((40, 75, 100, 60))
    return svg.svg(
        [
            svg.rect(x=i * 40, y=100 - x, width=28, height=x, fill=color)
            for i, x in heights
        ],
        view_box="0 0 640 100",
        role="img",
        aria_label="A chart",
    )


def page() -> c.HtmlPage:
    links = {"Home": "/", "Orders": "/orders", "Team": "/team"}
    brand = a(b("Everything"), href="/")
    top = c.NavBar(brand, c.Navigation(links, current="/orders"))
    dark = c.NavBar(
        span(b("Dark"), " Tuesday, 7:40"),
        c.Navigation(links, current="/orders"),
        invert=True,
    )
    plain = header(nav(a("Plain", href="/"), " ", a("Orders", href="#")))
    welcome = c.Hero(
        h1("Everything on one page"),
        p(TEXT),
        c.Cluster(
            c.ButtonLink("The main one", to="#", kind="primary"),
            c.ButtonLink("Another one", to="#"),
            gap="s",
        ),
        side=c.Card(h3("Today"), c.Stat("6:30 – 17:00", note="Also on Saturday")),
    )
    alone = c.Hero(h1("Without anything at the side"), p(TEXT))
    with_card = c.Band(
        c.WithSidebar(
            section(h2("Next to a card"), p(TEXT)),
            c.Sidebar(c.Card(h3("Today"), c.Stat("6:30 – 17:00"))),
            side_width="20rem",
        )
    )
    in_card = c.Card(h2("In a card"), *small_parts())
    side = c.Sidebar(c.Box(h2("In a sidebar"), *small_parts()))
    small_page = c.Stack(h2("A compact part"), *small_parts(), classes=["compact"])
    note = aside(h3("An aside"), p(TEXT))
    middle = c.Center(
        article(hgroup(h2("An article"), p("In the middle")), p(TEXT * 2))
    )
    cover = c.Cover(h2("A cover"), p("At the end"), min_height="20rem")
    parts = [texts(), lists(), tables(), fields(), messages(), cards(), menus()]
    content = main(
        *(welcome, *parts),
        section(h2("On the page"), *small_parts()),
        c.Band(h2("On a band"), *small_parts()),
        c.Band(h2("On a dark band"), *small_parts(), invert=True),
        c.WithSidebar(in_card, side, side_width="22rem"),
        *(alone, with_card, small_page, note, middle, cover, drawing()),
    )
    bottom = footer(p("Marlow's Bakery, 14 Mill Lane"), p(a("Write to us", href="#")))
    return c.HtmlPage(top, dark, plain, content, bottom, title="Everything", lang="en")
