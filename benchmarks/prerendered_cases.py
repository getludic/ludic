"""The same pages with functions decorated by ``prerender``.

What a pre-rendered function cannot do, such as formatting a number, is done with the
values before they are passed to it. The attributes typed as ``str`` do not accept
a t-string, so their text is prepared outside too.
"""

from collections.abc import Callable
from typing import Any

from ludic import Blank, prerender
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
    div,
    em,
    form,
    h1,
    head,
    html,
    input,
    label,
    option,
    p,
    select,
    table,
    tbody,
    td,
    textarea,
    th,
    thead,
    title,
    tr,
)
from ludic.types import AnyChildren

from .data import CARDS, COUNTRIES, FIELDS, LOREM, NOTE, PARAGRAPHS, PEOPLE


@prerender
def Person(id: int, name: str, email: str) -> div:
    return div(
        p(b("Name: "), name),
        p(b("Email: "), email),
        button(
            "Edit",
            hx_get=t"/people/{id}/edit",
            hx_target="#person",
            hx_swap="outerHTML",
            classes=["btn", "btn-primary"],
        ),
        id="person",
    )


def fragment() -> BaseElement:
    person = PEOPLE[9]
    return Person(person.id, person.name, person.email)


@prerender
def FormField(name: str, text: str, type: Any, value: str) -> div:
    return div(
        label(text, for_=name),
        input(type=type, id=name, name=name, value=value, required=True),
        class_="field",
    )


@prerender
def Choice(value: str, text: str, selected: bool) -> option:
    return option(text, value=value, selected=selected)


@prerender
def FormPage(fields: AnyChildren, countries: AnyChildren, note: str) -> html:
    return html(
        head(title("Edit Contact")),
        body(
            h1("Edit Contact"),
            form(
                fields,
                div(
                    label("Country", for_="country"),
                    select(countries, id="country", name="country"),
                    class_="field",
                ),
                div(
                    label("Note", for_="note"),
                    textarea(note, id="note", name="note", rows=5),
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


def form_page() -> BaseElement:
    return FormPage(
        Blank(*[FormField(f.name, f.label, f.type, f.value) for f in FIELDS]),
        Blank(*[Choice(value, text, value == "c7") for value, text in COUNTRIES]),
        NOTE,
    )


@prerender
def PersonRow(
    row_id: str, id: int, name: str, email: str, mailto: str, role: str, active: bool
) -> tr:
    return tr(
        td(id),
        td(name),
        td(a(email, href=mailto)),
        td(role),
        td("Yes" if active else "No"),
        td(
            button(
                "Delete",
                hx_delete=t"/people/{id}",
                hx_target="closest tr",
                class_="btn",
            )
        ),
        id=row_id,
    )


def table_1000() -> BaseElement:
    return table(
        thead(tr(th("ID"), th("Name"), th("Email"), th("Role"), th("Active"), th())),
        tbody(
            *(
                PersonRow(
                    f"person-{person.id}",
                    person.id,
                    person.name,
                    person.email,
                    f"mailto:{person.email}",
                    person.role,
                    person.active,
                )
                for person in PEOPLE
            )
        ),
        class_="table",
    )


@prerender
def Project(heading: str, text: str, url: str, owner: str, tasks: int) -> Card:
    # The links would look at the text of the URL to find out if it is external.
    return Card(
        H3(heading),
        Paragraph(text, Link("Read more", to=url, external=False)),
        Box(
            Box(
                Stack(
                    Pairs(items=[("owner", owner), ("open_tasks", tasks)]),
                    Cluster(
                        ButtonPrimary("Join", hx_post=url),
                        ButtonLink("Detail", to=url, external=False),
                    ),
                )
            )
        ),
    )


def catalog() -> BaseElement:
    return Stack(
        H1("Projects"),
        Grid(
            *(
                Project(
                    card["title"],
                    card["text"],
                    card["url"],
                    card["owner"],
                    card["tasks"],
                )
                for card in CARDS
            )
        ),
    )


@prerender
def Message(user: str, count: int, price: str, url: str) -> p:
    return p(
        t"Dear {b(user)}, you have {count} new {em('messages')} for {price} EUR. "
        t"{LOREM}See {a('the article', href=url)} for more."
    )


def text() -> BaseElement:
    return div(
        *(
            Message(item["user"], item["count"], f"{item['price']:.2f}", item["url"])
            for item in PARAGRAPHS
        )
    )


@prerender
def Welcome(text: str) -> Stack:
    return Stack(H1("Welcome"), Paragraph(text), Link("Sign in", to="/login"))


def styled_page() -> BaseElement:
    # The styles depend on the loaded components, so the head stays outside.
    return HtmlPage(Head(title="Welcome"), Body(Welcome(LOREM)), lang="en")


CASES: dict[str, Callable[[], BaseElement]] = {
    "fragment": fragment,
    "form": form_page,
    "table": table_1000,
    "catalog": catalog,
    "text": text,
    "page": styled_page,
}
