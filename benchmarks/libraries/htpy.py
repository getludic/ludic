"""The pages in htpy."""

from importlib import import_module
from typing import Any

from ..data import CARDS, COUNTRIES, FIELDS, LOREM, NOTE, PARAGRAPHS, PEOPLE
from .common import HTMX_CONFIG, VIEWPORT, Case, get_css

h: Any = import_module("htpy")
css = import_module("markupsafe").Markup(get_css())


def fragment() -> Any:
    person = PEOPLE[9]
    return h.div(id="person")[
        h.p[h.b["Name: "], person.name],
        h.p[h.b["Email: "], person.email],
        h.button(
            hx_get=f"/people/{person.id}/edit",
            hx_target="#person",
            hx_swap="outerHTML",
            class_="btn btn-primary",
        )["Edit"],
    ]


def form() -> Any:
    return h.html(lang="en")[
        h.head[h.title["Edit Contact"]],
        h.body[
            h.h1["Edit Contact"],
            h.form(id="contact", hx_post="/contacts/1", hx_target="this")[
                [
                    h.div(class_="field")[
                        h.label(for_=field.name)[field.label],
                        h.input(
                            type=field.type,
                            id=field.name,
                            name=field.name,
                            value=field.value,
                            required=True,
                        ),
                    ]
                    for field in FIELDS
                ],
                h.div(class_="field")[
                    h.label(for_="country")["Country"],
                    h.select(id="country", name="country")[
                        [
                            h.option(value=value, selected=value == "c7")[text]
                            for value, text in COUNTRIES
                        ]
                    ],
                ],
                h.div(class_="field")[
                    h.label(for_="note")["Note"],
                    h.textarea(id="note", name="note", rows=5)[NOTE],
                ],
                h.button(type="submit", class_="btn")["Save"],
            ],
        ],
    ]


def table() -> Any:
    return h.table(class_="table")[
        h.thead[
            h.tr[
                h.th["ID"],
                h.th["Name"],
                h.th["Email"],
                h.th["Role"],
                h.th["Active"],
                h.th,
            ]
        ],
        h.tbody[
            [
                h.tr(id=f"person-{person.id}")[
                    h.td[person.id],
                    h.td[person.name],
                    h.td[h.a(href=f"mailto:{person.email}")[person.email]],
                    h.td[person.role],
                    h.td["Yes" if person.active else "No"],
                    h.td[
                        h.button(
                            hx_delete=f"/people/{person.id}",
                            hx_target="closest tr",
                            class_="btn",
                        )["Delete"]
                    ],
                ]
                for person in PEOPLE
            ]
        ],
    ]


def _card(card: dict[str, Any]) -> Any:
    return h.div(class_="card")[
        h.h3[card["title"]],
        h.p[card["text"], h.a(href=card["url"])["Read more"]],
        h.div(class_="box")[
            h.div(class_="box")[
                h.div(class_="stack")[
                    h.dl[
                        h.dt["Owner"],
                        h.dd[card["owner"]],
                        h.dt["Open Tasks"],
                        h.dd[card["tasks"]],
                    ],
                    h.span(class_="cluster")[
                        h.button(hx_post=card["url"], class_="btn primary")["Join"],
                        h.a(href=card["url"], class_="btn")["Detail"],
                    ],
                ]
            ]
        ],
    ]


def catalog() -> Any:
    return h.div(class_="stack")[
        h.h1["Projects"], h.div(class_="grid")[[_card(card) for card in CARDS]]
    ]


def text() -> Any:
    return h.div[
        [
            h.p[
                "Dear ",
                h.b[item["user"]],
                f", you have {item['count']} new ",
                h.em["messages"],
                f" for {item['price']:.2f} EUR. {LOREM}See ",
                h.a(href=item["url"])["the article"],
                " for more.",
            ]
            for item in PARAGRAPHS
        ]
    ]


def page() -> Any:
    return h.html(lang="en")[
        h.head[
            h.title["Welcome"],
            h.meta(charset="utf-8"),
            h.meta(name="viewport", content=VIEWPORT),
            h.meta(name="htmx-config", content=HTMX_CONFIG),
            h.style(type="text/css")[css],
        ],
        h.body[
            h.div(class_="stack")[
                h.h1["Welcome"], h.p[LOREM], h.a(href="/login")["Sign in"]
            ]
        ],
    ]


CASES: dict[str, Case] = {
    "fragment": (fragment, str),
    "form": (form, str),
    "table": (table, str),
    "cards": (catalog, str),
    "catalog": (catalog, str),
    "text": (text, str),
    "page": (page, str),
}
