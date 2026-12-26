"""The benchmarked pages written in Ludic.

Every function builds a new tree of elements, it does not render it.
"""

from collections.abc import Callable

from ludic.base import BaseElement
from ludic.catalog.buttons import ButtonLink, ButtonPrimary
from ludic.catalog.cards import Card
from ludic.catalog.headers import H1, H3
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import Box, Cluster, Grid, Stack
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.typography import Link, Paragraph
from ludic.html import (
    a,
    b,
    body,
    button,
    dd,
    div,
    dl,
    dt,
    em,
    form,
    h1,
    h3,
    head,
    html,
    input,
    label,
    option,
    p,
    select,
    span,
    table,
    tbody,
    td,
    textarea,
    th,
    thead,
    title,
    tr,
)

from .data import CARDS, COUNTRIES, FIELDS, LOREM, NOTE, PARAGRAPHS, PEOPLE


def fragment() -> BaseElement:
    person = PEOPLE[9]
    return div(
        p(b("Name: "), person.name),
        p(b("Email: "), person.email),
        button(
            "Edit",
            hx_get=f"/people/{person.id}/edit",
            hx_target="#person",
            hx_swap="outerHTML",
            classes=["btn", "btn-primary"],
        ),
        id="person",
    )


def form_page() -> BaseElement:
    return html(
        head(title("Edit Contact")),
        body(
            h1("Edit Contact"),
            form(
                *(
                    div(
                        label(field.label, for_=field.name),
                        input(
                            type=field.type,
                            id=field.name,
                            name=field.name,
                            value=field.value,
                            required=True,
                        ),
                        class_="field",
                    )
                    for field in FIELDS
                ),
                div(
                    label("Country", for_="country"),
                    select(
                        *(
                            option(text, value=value, selected=value == "c7")
                            for value, text in COUNTRIES
                        ),
                        id="country",
                        name="country",
                    ),
                    class_="field",
                ),
                div(
                    label("Note", for_="note"),
                    textarea(NOTE, id="note", name="note", rows=5),
                    class_="field",
                ),
                button("Save", type="submit", class_="btn"),
                id="contact",
                hx_post="/contacts/1",
                hx_target="this",
            ),
        ),
        lang="en",
    )


def table_1000() -> BaseElement:
    return table(
        thead(tr(th("ID"), th("Name"), th("Email"), th("Role"), th("Active"), th())),
        tbody(
            *(
                tr(
                    td(person.id),
                    td(person.name),
                    td(a(person.email, href=f"mailto:{person.email}")),
                    td(person.role),
                    td("Yes" if person.active else "No"),
                    td(
                        button(
                            "Delete",
                            hx_delete=f"/people/{person.id}",
                            hx_target="closest tr",
                            class_="btn",
                        )
                    ),
                    id=f"person-{person.id}",
                )
                for person in PEOPLE
            )
        ),
        class_="table",
    )


def cards() -> BaseElement:
    """The same page as ``catalog`` with elements instead of components."""
    return div(
        h1("Projects"),
        div(
            *(
                div(
                    h3(card["title"]),
                    p(card["text"], a("Read more", href=card["url"])),
                    div(
                        div(
                            div(
                                dl(
                                    dt("Owner"),
                                    dd(card["owner"]),
                                    dt("Open Tasks"),
                                    dd(card["tasks"]),
                                ),
                                span(
                                    button(
                                        "Join",
                                        hx_post=card["url"],
                                        class_="btn primary",
                                    ),
                                    a("Detail", href=card["url"], class_="btn"),
                                    class_="cluster",
                                ),
                                class_="stack",
                            ),
                            class_="box",
                        ),
                        class_="box",
                    ),
                    class_="card",
                )
                for card in CARDS
            ),
            class_="grid",
        ),
        class_="stack",
    )


def catalog() -> BaseElement:
    return Stack(
        H1("Projects"),
        Grid(
            *(
                Card(
                    H3(card["title"]),
                    Paragraph(card["text"], Link("Read more", to=card["url"])),
                    Box(
                        Box(
                            Stack(
                                Pairs(
                                    items=[
                                        ("owner", card["owner"]),
                                        ("open_tasks", card["tasks"]),
                                    ]
                                ),
                                Cluster(
                                    ButtonPrimary("Join", hx_post=card["url"]),
                                    ButtonLink("Detail", to=card["url"]),
                                ),
                            )
                        )
                    ),
                )
                for card in CARDS
            )
        ),
    )


def text() -> BaseElement:
    return div(
        *(
            p(
                t"Dear {b(item['user'])}, you have {item['count']} new "
                t"{em('messages')} for {item['price']:.2f} EUR. "
                t"{LOREM}See {a('the article', href=item['url'])} for more."
            )
            for item in PARAGRAPHS
        )
    )


def styled_page() -> BaseElement:
    return HtmlPage(
        Head(title="Welcome"),
        Body(Stack(H1("Welcome"), Paragraph(LOREM), Link("Sign in", to="/login"))),
        lang="en",
    )


CASES: dict[str, Callable[[], BaseElement]] = {
    "fragment": fragment,
    "form": form_page,
    "table": table_1000,
    "cards": cards,
    "catalog": catalog,
    "text": text,
    "page": styled_page,
}
