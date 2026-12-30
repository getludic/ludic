from typing import Annotated, NotRequired, Self, override

from examples import ContactData, Page, init_db

from ludic.attrs import Attrs
from ludic.catalog.buttons import Button, ButtonDanger, ButtonPrimary
from ludic.catalog.forms import FieldMeta, Form, create_fields
from ludic.catalog.headers import H1, H2
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import Box, Cluster, Stack
from ludic.catalog.quotes import Quote
from ludic.web import Endpoint, LudicApp
from ludic.web.exceptions import NotFoundError
from ludic.web.parsers import Parser, ValidationError, not_empty

db = init_db()
app = LudicApp(debug=True)


def email_validator(email: str) -> str:
    if len(email.split("@")) != 2:
        raise ValidationError("Invalid email")
    return email


class ContactAttrs(Attrs):
    id: NotRequired[str]
    first_name: Annotated[str, not_empty, FieldMeta(label="First Name")]
    last_name: Annotated[str, FieldMeta(label="Last Name")]
    email: Annotated[
        str, FieldMeta(label="Email", type="email", parser=email_validator)
    ]


def contact_attrs(contact: ContactData) -> ContactAttrs:
    return ContactAttrs(
        id=contact.id,
        first_name=contact.first_name,
        last_name=contact.last_name,
        email=contact.email,
    )


@app.get("/")
async def index() -> Page:
    return Page(
        H1("Click To Edit"),
        Quote(
            "The click to edit pattern provides a way to offer inline editing "
            "of all or part of a record without a page refresh.",
            source_url="https://htmx.org/examples/click-to-edit/",
        ),
        H2("Demo"),
        Box(*[Contact(**contact_attrs(contact)) for contact in db.contacts.values()]),
    )


@app.endpoint("/contacts/{id}")
class Contact(Endpoint[ContactAttrs]):
    @classmethod
    async def get(cls, id: str) -> Self:
        contact = db.contacts.get(id)

        if contact is None:
            raise NotFoundError("Contact not found")

        return cls(**contact_attrs(contact))

    @classmethod
    async def put(cls, id: str, attrs: Parser[ContactAttrs]) -> Self:
        contact = db.contacts.get(id)

        if contact is None:
            raise NotFoundError("Contact not found")

        for key, value in attrs.validate().items():
            setattr(contact, key, value)

        return cls(**contact_attrs(contact))

    @override
    def render(self) -> Stack:
        return Stack(
            Pairs(items=self.attrs.items()),
            Cluster(
                Button(
                    "Click To Edit",
                    hx_get=self.url_for(ContactForm).path,
                    hx_target="closest .stack",
                    hx_swap="outerHTML",
                ),
            ),
        )


@app.endpoint("/contacts/{id}/form/")
class ContactForm(Endpoint[ContactAttrs]):
    @classmethod
    async def get(cls, id: str) -> Self:
        contact = db.contacts.get(id)

        if contact is None:
            raise NotFoundError("Contact not found")

        return cls(**contact_attrs(contact))

    @override
    def render(self) -> Form:
        return Form(
            *create_fields(self.attrs, spec=ContactAttrs),
            Cluster(
                ButtonPrimary("Submit"),
                ButtonDanger(
                    "Cancel",
                    hx_get=self.url_for(Contact).path,
                    hx_target="closest form",
                    hx_swap="outerHTML",
                ),
            ),
            hx_put=self.url_for(Contact).path,
            hx_target="this",
            hx_swap="outerHTML",
        )
