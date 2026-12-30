from ludic import svg
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.html import h1
from ludic.styles.themes import DarkTheme, LightTheme
from ludic.web import LudicApp

app = LudicApp()
orders = {"Mon": 42, "Tue": 58, "Wed": 35, "Thu": 71, "Fri": 90, "Sat": 64, "Sun": 23}
COLOR = "var(--ludic-colors-primary)"  # Of the light or the dark theme


def Bar(x: int, day: str, count: int) -> svg.g:
    return svg.g(
        svg.title(f"{day}: {count} orders"),  # Browsers show it next to the mouse
        svg.rect(x=x, y=100 - count, width=28, height=count, rx=3, fill=COLOR),
        svg.text(day, x=x + 14, y=116),
        svg.text(count, x=x + 14, y=131, font_weight="bold"),
        text_anchor="middle",
    )


def Chart(data: dict[str, int]) -> svg.svg:
    top = 100 - sum(data.values()) / len(data)
    return svg.svg(
        [Bar(i * 40, *item) for i, item in enumerate(data.items())],
        svg.line(x1=0, x2=320, y1=top, y2=top, stroke="currentColor"),
        svg.text("average", x=320, y=top - 5, text_anchor="end"),
        view_box="0 0 320 135",
        role="img",
        aria_label="Orders by day: " + ", ".join(f"{d} {n}" for d, n in data.items()),
        style={"max-width": "40rem", "fill": "currentColor", "font-size": "12px"},
    )


@app.get("/")
def index() -> HtmlPage:
    head = Head(title="Orders", theme=LightTheme(), dark_theme=DarkTheme())
    return HtmlPage(head, Body(h1("Orders of the week"), Chart(orders)), lang="en")
