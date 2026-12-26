"""The data shown by all the libraries, so that they render the same content."""

from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class Person:
    id: int
    name: str
    email: str
    role: str
    active: bool


@dataclass(frozen=True, slots=True)
class Field:
    name: str
    label: str
    type: Literal["text", "email", "tel", "url"]
    value: str


ROLES = ("Admin", "Editor", "Viewer")

# Every tenth name needs escaping, which is more than in a typical application.
PEOPLE = [
    Person(
        id=index,
        name=f"Tom & <Jerry> {index}" if index % 10 == 0 else f"Joe Smith {index}",
        email=f"joe.smith.{index}@example.com",
        role=ROLES[index % 3],
        active=index % 4 != 0,
    )
    for index in range(1, 1001)
]

FIELDS = [
    Field("first_name", "First Name", "text", "Joe"),
    Field("last_name", "Last Name", "text", "O'Neil & Sons"),
    Field("email", "Email", "email", "joe@example.com"),
    Field("phone", "Phone", "tel", "+420 123 456 789"),
    Field("street", "Street", "text", "221B Baker Street"),
    Field("city", "City", "text", "London"),
    Field("zip", "ZIP Code", "text", "NW1 6XE"),
    Field("website", "Website", "url", "https://example.com/?a=1&b=2"),
]
COUNTRIES = [(f"c{index}", f"Country {index}") for index in range(20)]
NOTE = 'Calls "before noon" only.\nPrefers <email>.'

CARDS: list[dict[str, Any]] = [
    {
        "title": f"Project {index}",
        "text": "A short description of the project & its goals. ",
        "url": f"/projects/{index}",
        "owner": f"Person {index}",
        "tasks": index * 3,
    }
    for index in range(20)
]

PARAGRAPHS: list[dict[str, Any]] = [
    {
        "user": f"user <{index}>",
        "count": index * 7,
        "price": index * 12.345,
        "url": f"/articles/{index}?page=1&size=10",
    }
    for index in range(50)
]
LOREM = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod "
    "tempor incididunt ut labore et dolore magna aliqua. "
)
