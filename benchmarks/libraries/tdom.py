"""The pages in tdom, which are t-strings with components as functions."""

from importlib import import_module
from string.templatelib import Template
from typing import Any

from ..data import CARDS, COUNTRIES, FIELDS, LOREM, NOTE, PARAGRAPHS, PEOPLE
from .common import HTMX_CONFIG, VIEWPORT, Case, get_css

html: Any = import_module("tdom").html
css = get_css()


def fragment() -> Template:
    person = PEOPLE[9]
    return t"""
        <div id="person">
            <p><b>Name: </b>{person.name}</p>
            <p><b>Email: </b>{person.email}</p>
            <button
                hx-get="/people/{person.id}/edit"
                hx-target="#person"
                hx-swap="outerHTML"
                class="btn btn-primary"
            >Edit</button>
        </div>
    """


def form() -> Template:
    fields = [
        t"""
            <div class="field">
                <label for={field.name}>{field.label}</label>
                <input
                    type={field.type}
                    id={field.name}
                    name={field.name}
                    value={field.value}
                    required
                />
            </div>
        """
        for field in FIELDS
    ]
    options = [
        t"<option value={value} selected={value == 'c7'}>{text}</option>"
        for value, text in COUNTRIES
    ]
    return t"""
        <!doctype html>
        <html lang="en">
            <head><title>Edit Contact</title></head>
            <body>
                <h1>Edit Contact</h1>
                <form id="contact" hx-post="/contacts/1" hx-target="this">
                    {fields}
                    <div class="field">
                        <label for="country">Country</label>
                        <select id="country" name="country">{options}</select>
                    </div>
                    <div class="field">
                        <label for="note">Note</label>
                        <textarea id="note" name="note" rows="5">{NOTE}</textarea>
                    </div>
                    <button type="submit" class="btn">Save</button>
                </form>
            </body>
        </html>
    """


def table() -> Template:
    rows = [
        t"""
            <tr id="person-{person.id}">
                <td>{person.id}</td>
                <td>{person.name}</td>
                <td><a href="mailto:{person.email}">{person.email}</a></td>
                <td>{person.role}</td>
                <td>{"Yes" if person.active else "No"}</td>
                <td>
                    <button
                        hx-delete="/people/{person.id}"
                        hx-target="closest tr"
                        class="btn"
                    >Delete</button>
                </td>
            </tr>
        """
        for person in PEOPLE
    ]
    return t"""
        <table class="table">
            <thead>
                <tr>
                    <th>ID</th>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Active</th>
                    <th></th>
                </tr>
            </thead>
            <tbody>{rows}</tbody>
        </table>
    """


def Card(*, title: str, text: str, url: str, owner: str, tasks: int) -> Template:
    return t"""
        <div class="card">
            <h3>{title}</h3>
            <p>{text}<a href={url}>Read more</a></p>
            <div class="box">
                <div class="box">
                    <div class="stack">
                        <dl>
                            <dt>Owner</dt>
                            <dd>{owner}</dd>
                            <dt>Open Tasks</dt>
                            <dd>{tasks}</dd>
                        </dl>
                        <span class="cluster">
                            <button hx-post={url} class="btn primary">Join</button>
                            <a href={url} class="btn">Detail</a>
                        </span>
                    </div>
                </div>
            </div>
        </div>
    """


def _projects(cards: list[Template]) -> Template:
    return t"""
        <div class="stack">
            <h1>Projects</h1>
            <div class="grid">{cards}</div>
        </div>
    """


def cards() -> Template:
    """Call the function directly, so that only its template is nested."""
    return _projects([Card(**card) for card in CARDS])


def catalog() -> Template:
    """Use the function as a component, which tdom calls when it renders."""
    return _projects([t"<{Card} {card} />" for card in CARDS])


def text() -> Template:
    paragraphs = [
        t"""
            <p>
                Dear <b>{item["user"]}</b>, you have {item["count"]} new
                <em>messages</em> for {item["price"]:.2f} EUR.
                {LOREM}See <a href={item["url"]}>the article</a> for more.
            </p>
        """
        for item in PARAGRAPHS
    ]
    return t"<div>{paragraphs}</div>"


def page() -> Template:
    return t"""
        <!doctype html>
        <html lang="en">
            <head>
                <title>Welcome</title>
                <meta charset="utf-8" />
                <meta name="viewport" content={VIEWPORT} />
                <meta name="htmx-config" content={HTMX_CONFIG} />
                <style type="text/css">{css:safe}</style>
            </head>
            <body>
                <div class="stack">
                    <h1>Welcome</h1>
                    <p>{LOREM}</p>
                    <a href="/login">Sign in</a>
                </div>
            </body>
        </html>
    """


CASES: dict[str, Case] = {
    "fragment": (fragment, html),
    "form": (form, html),
    "table": (table, html),
    "cards": (cards, html),
    "catalog": (catalog, html),
    "text": (text, html),
    "page": (page, html),
}
