"""The page of the Sun Valley Cooperative: what the three roofs do."""

from ludic import catalog as c
from ludic.html import a, b, footer, h1, h2, h3, main, p, section

from ..data import solar as data

YEAR, MONTH = data.TODAY.year, data.TODAY.month
MAIL = "mailto:ruth@sun-valley.example"
ROOFS = [roof.name for roof in data.ROOFS]


def made(year: int, month: int, *roofs: str) -> int:
    """How much the roofs made in one month, all of them without a name."""
    return sum(data.MADE[year][x][month - 1] for x in roofs or ROOFS)


def made_until_now(year: int, *roofs: str) -> int:
    return sum(made(year, month, *roofs) for month in range(1, MONTH + 1))


def write(number: int) -> int | str:
    # The text "910" would not count as a number and move the column to the left
    return f"{number:,}" if number > 999 else number


def stat(number: str, label: str, now: int, before: int) -> c.Stat:
    """A large number, with a green note for more than last year or a red one."""
    percent = round((now / before - 1) * 100)
    if percent < 0:
        note = f"{-percent} % less than last year"
        return c.Stat(number, label=label, note=note, kind="danger")
    note = f"{percent} % more than last year"
    return c.Stat(number, label=label, note=note, kind="success")


def roof_card(roof: data.Roof) -> c.Card:
    is_fine = roof.state == "working"
    state = c.Badge(
        "Working" if is_fine else "Too little", kind="success" if is_fine else "warning"
    )
    now, before = made(YEAR, MONTH, roof.name), made(YEAR - 1, MONTH, roof.name)
    number = stat(f"{now:,} kWh", "This month", now, before)
    top = c.Cluster(h3(roof.name), state, justify="space-between")
    facts = c.Pairs({"Panels": roof.panels, "Since": roof.since})
    return c.Card(top, number, p(roof.note), facts)


def roof_chart() -> c.BarChart:
    years = YEAR - 1, YEAR
    bars = {x: {str(year): made_until_now(year, x) for year in years} for x in ROOFS}
    return c.BarChart(bars, format="{:,} kWh")


def month_chart() -> c.BarChart:
    bars = {
        name[:3]: {
            str(YEAR - 1): made(YEAR - 1, month),
            str(YEAR): made(YEAR, month) if month <= MONTH else None,
        }
        for month, name in enumerate(data.MONTHS, 1)
    }
    return c.BarChart(bars, format="{:,} kWh")


def month_row(month: int) -> dict[str, object]:
    return {
        "kWh": data.MONTHS[month - 1][:3],
        str(YEAR): b(write(made(YEAR, month))),
        str(YEAR - 1): write(made(YEAR - 1, month)),
        **{x: write(made(YEAR, month, x)) for x in ROOFS},
    }


def page() -> c.HtmlPage:
    links = {"Roofs": "#roofs", "Numbers": "#numbers", "Money": "#money"}
    menu = c.NavBar(a(b(data.NAME), href="#"), c.Navigation(links | {"Join": "#join"}))
    month, month_before = made(YEAR, MONTH), made(YEAR - 1, MONTH)
    year, year_before = made_until_now(YEAR), made_until_now(YEAR - 1)
    homes = f"{round(month / data.HOUSEHOLD_YEAR * 12)} households"
    homes_year = f"{round(year / data.HOUSEHOLD_YEAR)} households"
    enough = f"Enough in {data.MONTHS[MONTH - 1]} for"
    enough_year = "Since January, enough for a whole year for"
    stats = c.Switcher(
        stat(homes, enough, month, month_before),
        stat(homes_year, enough_year, year, year_before),
    )
    problems = [
        c.Message(c.Title(f"{x.name}: {x.state}"), x.note, kind="warning")
        for x in data.ROOFS
        if x.state != "working"
    ]
    welcome = c.Hero(h1(data.CLAIM), stats, *problems)
    cards = c.Grid(map(roof_card, data.ROOFS), columns=3)
    roofs = section(
        h2("Our three roofs", id="roofs"), cards, h3("Since January"), roof_chart()
    )
    table = c.Table(month_row(x) for x in range(1, MONTH + 1))
    numbers = section(h2("Every month", id="numbers"), month_chart(), table)
    money = section(
        h2(f"Where the money of {YEAR - 1} went", id="money"),
        c.Table(
            {"What": x, "Euros": f"€{n:,}", "Why": why} for x, n, why in data.MONEY
        ),
        p(f"Together, the roofs earned €{data.EARNED:,}."),
    )
    answers = [section(h3(question), p(answer)) for question, answer in data.QUESTIONS]
    questions = section(h2("What people ask"), c.Grid(answers, columns=3))
    join = c.Band(
        h2("A fourth roof, with you", id="join"),
        p(data.FOURTH_ROOF),
        p(b(data.MEETING)),
        c.ButtonLink("Write to Ruth", to=MAIL, kind="primary"),
    )
    content = main(welcome, roofs, numbers, money, questions, join)
    bottom = footer(p(data.CONTACT))
    return c.HtmlPage(menu, content, bottom, title=data.NAME, lang="en")
