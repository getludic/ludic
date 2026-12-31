from typing import Annotated, NotRequired, Self, override

from examples import Page, PersonData, init_db

from ludic.attrs import Attrs
from ludic.catalog.buttons import (
    ButtonPrimary,
    ButtonSecondary,
    ButtonSuccess,
)
from ludic.catalog.forms import InputField
from ludic.catalog.headers import H1, H2
from ludic.catalog.layouts import Cluster
from ludic.catalog.quotes import Quote
from ludic.catalog.tables import ColumnMeta, Table, TableHead, TableRow
from ludic.types import JavaScript
from ludic.web import Endpoint, LudicApp
from ludic.web.exceptions import NotFoundError
from ludic.web.parsers import Parser, not_empty

db = init_db()
app = LudicApp(debug=True)


class PersonAttrs(Attrs):
    id: NotRequired[str]
    name: Annotated[str, not_empty, ColumnMeta()]
    email: Annotated[str, not_empty, ColumnMeta()]


class PeopleAttrs(Attrs):
    people: list[PersonAttrs]


def person_attrs(person: PersonData) -> PersonAttrs:
    return PersonAttrs(
        id=person.id,
        name=person.name,
        email=person.email,
    )


@app.get("/")
async def index() -> Page:
    return Page(
        H1("Edit Row"),
        Quote(
            "This example shows how to implement editable rows.",
            source_url="https://htmx.org/examples/edit-row/",
        ),
        H2("Demo"),
        await PeopleTable.get(),
    )


@app.endpoint("/people/{id}")
class PersonRow(Endpoint[PersonAttrs]):
    on_click_script: JavaScript = JavaScript(
        """
        let editing = document.querySelector('.editing')

        if (editing) {
            alert('You are already editing a row')
        } else {
            htmx.trigger(this, 'edit')
        }
        """
    )

    @classmethod
    async def put(cls, id: str, data: Parser[PersonAttrs]) -> Self:
        person = db.people.get(id)

        if person is None:
            raise NotFoundError("Person not found")

        for attr, value in data.validate().items():
            setattr(person, attr, value)

        return cls(**person_attrs(person))

    @classmethod
    async def get(cls, id: str) -> Self:
        person = db.people.get(id)

        if person is None:
            raise NotFoundError("Person not found")

        return cls(**person_attrs(person))

    @override
    def render(self) -> TableRow:
        return TableRow(
            self.attrs["name"],
            self.attrs["email"],
            ButtonPrimary(
                "Edit",
                hx_get=self.url_for(PersonForm).path,
                hx_target="closest tr",
                hx_swap="outerHTML",
                hx_trigger="edit",
                on_click=self.on_click_script,
                size="small",
            ),
        )


@app.endpoint("/people/{id}/form/")
class PersonForm(Endpoint[PersonAttrs]):
    @classmethod
    async def get(cls, id: str) -> Self:
        person = db.people.get(id)

        if person is None:
            raise NotFoundError("Person not found")

        return cls(**person_attrs(person))

    @override
    def render(self) -> TableRow:
        return TableRow(
            InputField(
                name="name",
                value=self.attrs["name"],
                aria_label="Name",
                required=True,
            ),
            InputField(
                name="email",
                value=self.attrs["email"],
                aria_label="Email",
                required=True,
            ),
            Cluster(
                ButtonSecondary(
                    "Cancel",
                    hx_get=self.url_for(PersonRow).path,
                    hx_target="closest tr",
                    hx_swap="outerHTML",
                    size="small",
                ),
                ButtonSuccess(
                    "Save",
                    hx_put=self.url_for(PersonRow).path,
                    hx_target="closest tr",
                    hx_swap="outerHTML",
                    hx_include="closest tr",
                    size="small",
                ),
                classes=["cluster-small", "centered"],
            ),
            classes=["editing"],
        )


@app.endpoint("/people/")
class PeopleTable(Endpoint[PeopleAttrs]):
    @classmethod
    async def get(cls) -> Self:
        return cls(people=[person_attrs(person) for person in db.people.values()])

    @override
    def render(self) -> Table[TableHead, PersonRow]:
        return Table[TableHead, PersonRow](
            TableHead("Name", "Email", "Action"),
            *(PersonRow(**person) for person in self.attrs["people"]),
            classes=["text-align-center"],
        )
