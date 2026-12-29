# /// script
# requires-python = ">=3.14"
# dependencies = ["ludic[full]>=1.6"]
# ///
from typing import Literal

import uvicorn

from ludic import Attrs
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.html import button, form, h1, input, label, table, tbody, td, th, thead, tr
from ludic.web import LudicApp
from ludic.web.parsers import Parser

app = LudicApp()


class Book(Attrs):
    title: str
    year: int


books: list[Book] = [
    {"title": "Emma", "year": 1815},
    {"title": "Frankenstein", "year": 1818},
    {"title": "Dracula", "year": 1897},
]


def BookRow(book: Book) -> tr:
    return tr(td(book["title"]), td(book["year"]))


def Field(name: str, type: Literal["text", "number"] = "text") -> label:
    return label(name.capitalize(), input(name=name, type=type, required=True))


@app.get("/")
def index() -> HtmlPage:
    return HtmlPage(
        Head(title="Books"),
        Body(
            h1("Books"),
            table(
                thead(tr(th("Title"), th("Year"))),
                tbody(map(BookRow, books), id="books"),
            ),
            form(
                Field("title"),
                Field("year", type="number"),
                button("Add"),
                hx_post="/books",
                hx_target="#books",
                hx_swap="beforeend",
            ),
            htmx_version="2.0.11",
        ),
        lang="en",
    )


@app.post("/books")
def add_book(data: Parser[Book]) -> tr:
    book = data.validate()
    books.append(book)
    return BookRow(book)


if __name__ == "__main__":
    uvicorn.run(app)
