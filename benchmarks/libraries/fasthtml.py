"""The pages in FastHTML, rendered with fastcore."""

from importlib import import_module
from typing import Any

from ..data import CARDS, COUNTRIES, FIELDS, LOREM, NOTE, PARAGRAPHS, PEOPLE
from .common import HTMX_CONFIG, VIEWPORT, Case, get_css

h: Any = import_module("fasthtml.components")
to_xml: Any = import_module("fastcore.xml").to_xml
css = import_module("fastcore.xml").NotStr(get_css())


def fragment() -> Any:
    person = PEOPLE[9]
    return h.Div(
        h.P(h.B("Name: "), person.name),
        h.P(h.B("Email: "), person.email),
        h.Button(
            "Edit",
            hx_get=f"/people/{person.id}/edit",
            hx_target="#person",
            hx_swap="outerHTML",
            cls="btn btn-primary",
        ),
        id="person",
    )


def form() -> Any:
    return h.Html(
        h.Head(h.Title("Edit Contact")),
        h.Body(
            h.H1("Edit Contact"),
            h.Form(
                *[
                    h.Div(
                        h.Label(field.label, _for=field.name),
                        h.Input(
                            type=field.type,
                            id=field.name,
                            name=field.name,
                            value=field.value,
                            required=True,
                        ),
                        cls="field",
                    )
                    for field in FIELDS
                ],
                h.Div(
                    h.Label("Country", _for="country"),
                    h.Select(
                        *[
                            h.Option(text, value=value, selected=value == "c7")
                            for value, text in COUNTRIES
                        ],
                        id="country",
                        name="country",
                    ),
                    cls="field",
                ),
                h.Div(
                    h.Label("Note", _for="note"),
                    h.Textarea(NOTE, id="note", name="note", rows=5),
                    cls="field",
                ),
                h.Button("Save", type="submit", cls="btn"),
                id="contact",
                name=False,  # The id would be used as the name otherwise
                hx_post="/contacts/1",
                hx_target="this",
            ),
        ),
        lang="en",
    )


def table() -> Any:
    return h.Table(
        h.Thead(
            h.Tr(
                h.Th("ID"),
                h.Th("Name"),
                h.Th("Email"),
                h.Th("Role"),
                h.Th("Active"),
                h.Th(),
            )
        ),
        h.Tbody(
            *[
                h.Tr(
                    h.Td(person.id),
                    h.Td(person.name),
                    h.Td(h.A(person.email, href=f"mailto:{person.email}")),
                    h.Td(person.role),
                    h.Td("Yes" if person.active else "No"),
                    h.Td(
                        h.Button(
                            "Delete",
                            hx_delete=f"/people/{person.id}",
                            hx_target="closest tr",
                            cls="btn",
                        )
                    ),
                    id=f"person-{person.id}",
                )
                for person in PEOPLE
            ]
        ),
        cls="table",
    )


def _card(card: dict[str, Any]) -> Any:
    return h.Div(
        h.H3(card["title"]),
        h.P(card["text"], h.A("Read more", href=card["url"])),
        h.Div(
            h.Div(
                h.Div(
                    h.Dl(
                        h.Dt("Owner"),
                        h.Dd(card["owner"]),
                        h.Dt("Open Tasks"),
                        h.Dd(card["tasks"]),
                    ),
                    h.Span(
                        h.Button("Join", hx_post=card["url"], cls="btn primary"),
                        h.A("Detail", href=card["url"], cls="btn"),
                        cls="cluster",
                    ),
                    cls="stack",
                ),
                cls="box",
            ),
            cls="box",
        ),
        cls="card",
    )


def catalog() -> Any:
    return h.Div(
        h.H1("Projects"),
        h.Div(*[_card(card) for card in CARDS], cls="grid"),
        cls="stack",
    )


def text() -> Any:
    return h.Div(
        *[
            h.P(
                "Dear ",
                h.B(item["user"]),
                f", you have {item['count']} new ",
                h.Em("messages"),
                f" for {item['price']:.2f} EUR. {LOREM}See ",
                h.A("the article", href=item["url"]),
                " for more.",
            )
            for item in PARAGRAPHS
        ]
    )


def page() -> Any:
    return h.Html(
        h.Head(
            h.Title("Welcome"),
            h.Meta(charset="utf-8"),
            h.Meta(name="viewport", content=VIEWPORT),
            h.Meta(name="htmx-config", content=HTMX_CONFIG),
            h.Style(css, type="text/css"),
        ),
        h.Body(
            h.Div(
                h.H1("Welcome"),
                h.P(LOREM),
                h.A("Sign in", href="/login"),
                cls="stack",
            )
        ),
        lang="en",
    )


def render(element: Any) -> str:
    return str(to_xml(element, indent=False))


CASES: dict[str, Case] = {
    "fragment": (fragment, render),
    "form": (form, render),
    "table": (table, render),
    "cards": (catalog, render),
    "catalog": (catalog, render),
    "text": (text, render),
    "page": (page, render),
}
