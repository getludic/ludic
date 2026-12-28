"""The pages as f-strings with values escaped by MarkupSafe, which nobody should do.

There is no tree and no template. Compiled libraries can still be faster, because
escaping a value with MarkupSafe costs about as much as the rest.
"""

from importlib import import_module
from typing import Any

from ..data import CARDS, COUNTRIES, FIELDS, LOREM, NOTE, PARAGRAPHS, PEOPLE
from .common import HTMX_CONFIG, VIEWPORT, Case, get_css

esc: Any = import_module("markupsafe").escape
css = get_css()


def fragment(_: Any) -> str:
    person = PEOPLE[9]
    return (
        f'<div id="person"><p><b>Name: </b>{esc(person.name)}</p>'
        f"<p><b>Email: </b>{esc(person.email)}</p>"
        f'<button hx-get="/people/{person.id}/edit" hx-target="#person" '
        f'hx-swap="outerHTML" class="btn btn-primary">Edit</button></div>'
    )


def form(_: Any) -> str:
    fields = "".join(
        f'<div class="field"><label for="{esc(field.name)}">{esc(field.label)}'
        f'</label><input type="{esc(field.type)}" id="{esc(field.name)}" '
        f'name="{esc(field.name)}" value="{esc(field.value)}" required></div>'
        for field in FIELDS
    )
    options = "".join(
        f'<option value="{esc(value)}"{" selected" if value == "c7" else ""}>'
        f"{esc(text)}</option>"
        for value, text in COUNTRIES
    )
    return (
        '<!doctype html>\n<html lang="en"><head><title>Edit Contact</title></head>'
        '<body><h1>Edit Contact</h1><form id="contact" hx-post="/contacts/1" '
        f'hx-target="this">{fields}<div class="field"><label for="country">Country'
        f'</label><select id="country" name="country">{options}</select></div>'
        '<div class="field"><label for="note">Note</label>'
        f'<textarea id="note" name="note" rows="5">{esc(NOTE)}</textarea></div>'
        '<button type="submit" class="btn">Save</button></form></body></html>'
    )


def table(_: Any) -> str:
    rows = "".join(
        f'<tr id="person-{person.id}"><td>{person.id}</td>'
        f'<td>{esc(person.name)}</td><td><a href="mailto:{esc(person.email)}">'
        f"{esc(person.email)}</a></td><td>{esc(person.role)}</td>"
        f"<td>{'Yes' if person.active else 'No'}</td>"
        f'<td><button hx-delete="/people/{person.id}" hx-target="closest tr" '
        'class="btn">Delete</button></td></tr>'
        for person in PEOPLE
    )
    return (
        '<table class="table"><thead><tr><th>ID</th><th>Name</th><th>Email</th>'
        "<th>Role</th><th>Active</th><th></th></tr></thead>"
        f"<tbody>{rows}</tbody></table>"
    )


def catalog(_: Any) -> str:
    cards = "".join(
        f'<div class="card"><h3>{esc(card["title"])}</h3><p>{esc(card["text"])}'
        f'<a href="{esc(card["url"])}">Read more</a></p><div class="box">'
        f'<div class="box"><div class="stack"><dl><dt>Owner</dt>'
        f"<dd>{esc(card['owner'])}</dd><dt>Open Tasks</dt>"
        f'<dd>{esc(card["tasks"])}</dd></dl><span class="cluster">'
        f'<button hx-post="{esc(card["url"])}" class="btn primary">Join</button>'
        f'<a href="{esc(card["url"])}" class="btn">Detail</a>'
        "</span></div></div></div></div>"
        for card in CARDS
    )
    return f'<div class="stack"><h1>Projects</h1><div class="grid">{cards}</div></div>'


def text(_: Any) -> str:
    paragraphs = "".join(
        f"<p>Dear <b>{esc(item['user'])}</b>, you have {item['count']} new "
        f"<em>messages</em> for {item['price']:.2f} EUR. {esc(LOREM)}See "
        f'<a href="{esc(item["url"])}">the article</a> for more.</p>'
        for item in PARAGRAPHS
    )
    return f"<div>{paragraphs}</div>"


def page(_: Any) -> str:
    return (
        '<!doctype html>\n<html lang="en"><head><title>Welcome</title>'
        '<meta charset="utf-8">'
        f'<meta name="viewport" content="{VIEWPORT}"><meta name="htmx-config" '
        f'content="{esc(HTMX_CONFIG)}"><style type="text/css">{css}</style></head>'
        f'<body><div class="stack"><h1>Welcome</h1><p>{esc(LOREM)}</p>'
        '<a href="/login">Sign in</a></div></body></html>'
    )


CASES: dict[str, Case] = {
    "fragment": (lambda: None, fragment),
    "form": (lambda: None, form),
    "table": (lambda: None, table),
    "cards": (lambda: None, catalog),
    "catalog": (lambda: None, catalog),
    "text": (lambda: None, text),
    "page": (lambda: None, page),
}
