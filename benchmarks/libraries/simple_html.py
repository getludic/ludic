"""The pages in simple-html, which is compiled with mypyc."""

from importlib import import_module
from typing import Any

from ..data import CARDS, COUNTRIES, FIELDS, LOREM, NOTE, PARAGRAPHS, PEOPLE
from .common import HTMX_CONFIG, VIEWPORT, Case, get_css

h: Any = import_module("simple_html")
css = h.SafeString(get_css())


def fragment() -> Any:
    person = PEOPLE[9]
    return h.div(
        {"id": "person"},
        h.p(h.b("Name: "), person.name),
        h.p(h.b("Email: "), person.email),
        h.button(
            {
                "hx-get": f"/people/{person.id}/edit",
                "hx-target": "#person",
                "hx-swap": "outerHTML",
                "class": "btn btn-primary",
            },
            "Edit",
        ),
    )


def form() -> Any:
    return [
        h.DOCTYPE_HTML5,
        h.html(
            {"lang": "en"},
            h.head(h.title("Edit Contact")),
            h.body(
                h.h1("Edit Contact"),
                h.form(
                    {"id": "contact", "hx-post": "/contacts/1", "hx-target": "this"},
                    [
                        h.div(
                            {"class": "field"},
                            h.label({"for": field.name}, field.label),
                            h.input_(
                                {
                                    "type": field.type,
                                    "id": field.name,
                                    "name": field.name,
                                    "value": field.value,
                                    "required": None,
                                }
                            ),
                        )
                        for field in FIELDS
                    ],
                    h.div(
                        {"class": "field"},
                        h.label({"for": "country"}, "Country"),
                        h.select(
                            {"id": "country", "name": "country"},
                            [
                                h.option(
                                    {"value": value, "selected": None}
                                    if value == "c7"
                                    else {"value": value},
                                    text,
                                )
                                for value, text in COUNTRIES
                            ],
                        ),
                    ),
                    h.div(
                        {"class": "field"},
                        h.label({"for": "note"}, "Note"),
                        h.textarea({"id": "note", "name": "note", "rows": 5}, NOTE),
                    ),
                    h.button({"type": "submit", "class": "btn"}, "Save"),
                ),
            ),
        ),
    ]


def table() -> Any:
    return h.table(
        {"class": "table"},
        h.thead(
            h.tr(
                h.th("ID"),
                h.th("Name"),
                h.th("Email"),
                h.th("Role"),
                h.th("Active"),
                h.th,
            )
        ),
        h.tbody(
            [
                h.tr(
                    {"id": f"person-{person.id}"},
                    h.td(person.id),
                    h.td(person.name),
                    h.td(h.a({"href": f"mailto:{person.email}"}, person.email)),
                    h.td(person.role),
                    h.td("Yes" if person.active else "No"),
                    h.td(
                        h.button(
                            {
                                "hx-delete": f"/people/{person.id}",
                                "hx-target": "closest tr",
                                "class": "btn",
                            },
                            "Delete",
                        )
                    ),
                )
                for person in PEOPLE
            ]
        ),
    )


def _card(card: dict[str, Any]) -> Any:
    return h.div(
        {"class": "card"},
        h.h3(card["title"]),
        h.p(card["text"], h.a({"href": card["url"]}, "Read more")),
        h.div(
            {"class": "box"},
            h.div(
                {"class": "box"},
                h.div(
                    {"class": "stack"},
                    h.dl(
                        h.dt("Owner"),
                        h.dd(card["owner"]),
                        h.dt("Open Tasks"),
                        h.dd(card["tasks"]),
                    ),
                    h.span(
                        {"class": "cluster"},
                        h.button(
                            {"hx-post": card["url"], "class": "btn primary"}, "Join"
                        ),
                        h.a({"href": card["url"], "class": "btn"}, "Detail"),
                    ),
                ),
            ),
        ),
    )


def catalog() -> Any:
    return h.div(
        {"class": "stack"},
        h.h1("Projects"),
        h.div({"class": "grid"}, [_card(card) for card in CARDS]),
    )


def text() -> Any:
    return h.div(
        [
            h.p(
                "Dear ",
                h.b(item["user"]),
                f", you have {item['count']} new ",
                h.em("messages"),
                f" for {item['price']:.2f} EUR. {LOREM}See ",
                h.a({"href": item["url"]}, "the article"),
                " for more.",
            )
            for item in PARAGRAPHS
        ]
    )


def page() -> Any:
    return [
        h.DOCTYPE_HTML5,
        h.html(
            {"lang": "en"},
            h.head(
                h.title("Welcome"),
                h.meta({"charset": "utf-8"}),
                h.meta({"name": "viewport", "content": VIEWPORT}),
                h.meta({"name": "htmx-config", "content": HTMX_CONFIG}),
                h.style({"type": "text/css"}, css),
            ),
            h.body(
                h.div(
                    {"class": "stack"},
                    h.h1("Welcome"),
                    h.p(LOREM),
                    h.a({"href": "/login"}, "Sign in"),
                )
            ),
        ),
    ]


CASES: dict[str, Case] = {
    "fragment": (fragment, h.render),
    "form": (form, h.render),
    "table": (table, h.render),
    "cards": (catalog, h.render),
    "catalog": (catalog, h.render),
    "text": (text, h.render),
    "page": (page, h.render),
}
