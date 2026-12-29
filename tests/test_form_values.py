"""Forms created from data must show the data and must not change it when saved."""

from dataclasses import dataclass
from typing import Annotated, Any

import pytest
from starlette.datastructures import FormData

from ludic.attrs import Attrs
from ludic.catalog.forms import FieldMeta, Form, create_fields
from ludic.catalog.tables import ColumnMeta, Table, create_rows
from ludic.web.parsers import ListParser, Parser

from .forms import submitted_data

SIZES = FieldMeta(
    kind="select",
    label=None,
    parser=int,
    attrs={
        "options": [
            {"value": "0", "label": "Small"},
            {"value": "1", "label": "Medium", "selected": True},
            {"value": "2", "label": "Large"},
        ]
    },
)


class ItemAttrs(Attrs, total=False):
    name: Annotated[str, FieldMeta()]
    count: Annotated[int, FieldMeta(parser=int)]
    note: Annotated[str, FieldMeta(kind="textarea")]
    active: Annotated[bool, FieldMeta(kind="checkbox")]
    size: Annotated[int, SIZES]


@dataclass
class Item:
    name: str | None = None
    count: int | None = None
    note: str | None = None
    active: bool | None = None
    size: int | None = None


@pytest.mark.parametrize(
    "data",
    [
        {"name": "Pen", "count": 3, "note": "Blue", "active": True, "size": 2},
        {"name": "", "count": 0, "note": "", "active": False, "size": 0},
    ],
)
def test_unchanged_form_keeps_data(data: dict[str, Any]) -> None:
    for attrs in (data, Item(**data)):
        fields = create_fields(attrs, spec=ItemAttrs)
        assert len(fields) == len(data)
        form_data = FormData(submitted_data(Form(*fields).to_html()))
        parsed = Parser[ItemAttrs](form_data).validate()
        # Browsers do not submit an unticked checkbox
        assert {"active": False, **parsed} == data


def test_missing_values_have_no_field() -> None:
    assert create_fields({}, spec=ItemAttrs) == ()
    assert create_fields({"name": None, "active": None}, spec=ItemAttrs) == ()
    assert create_fields(Item(), spec=ItemAttrs) == ()
    assert create_fields(object(), spec=ItemAttrs) == ()


def test_keys_do_not_clash_with_attributes_of_dict() -> None:
    class OrderAttrs(Attrs, total=False):
        items: Annotated[str, FieldMeta()]

    assert create_fields({}, spec=OrderAttrs) == ()
    (field,) = create_fields({"items": ""}, spec=OrderAttrs)
    assert submitted_data(field.to_html()) == {"items": ""}


def test_password_from_a_form_is_not_written_back() -> None:
    class Login(Attrs):
        name: Annotated[str, FieldMeta()]
        password: Annotated[str, FieldMeta(type="password")]

    @dataclass
    class User:
        name: str = "Joe"
        password: str = "hunter2"  # noqa: S105

    data = {"name": "Joe", "password": "hunter2"}
    name, password = create_fields(FormData(data), spec=Login)
    assert 'value="Joe"' in name.to_html()
    assert 'type="password"' in password.to_html()
    assert "hunter2" not in password.to_html()
    assert "None" not in password.to_html()
    for attrs in (data, User()):
        _, password = create_fields(attrs, spec=Login)
        assert 'value="hunter2"' in password.to_html()


def test_object_with_only_get() -> None:
    class Store:
        def get(self, name: str) -> str | None:
            return "Pen" if name == "name" else None

    (field,) = create_fields(Store(), spec=ItemAttrs)
    assert submitted_data(field.to_html()) == {"name": "Pen"}


@pytest.mark.parametrize(
    ("value", "selected"),
    [
        (0, ["0"]),
        ("2", ["2"]),
        (1, ["1"]),
        (None, ["1"]),
        (9, ["1"]),
        ([0, 2], ["0", "2"]),
    ],
)
def test_select_marks_current_value(value: Any, selected: list[str]) -> None:
    html = SIZES.format("size", value).to_html()
    assert html.count("selected=") == len(selected)
    for option in selected:
        assert f'<option value="{option}" selected="selected">' in html


def test_select_without_matching_option() -> None:
    attrs: Any = {"options": [{"value": "None"}, {"value": "a"}]}
    meta = FieldMeta(kind="select", attrs=attrs)
    for value in (None, "b", ""):
        assert "selected" not in meta.format("x", value).to_html()


def test_checkbox_values() -> None:
    meta = FieldMeta(kind="checkbox")
    for value in (False, 0, None):
        assert "checked" not in meta.format("active", value).to_html()
    for value in (True, 1):
        assert 'checked="checked"' in meta.format("active", value).to_html()

    meta = FieldMeta(kind="checkbox", attrs={"value": "yes"})
    data = submitted_data(meta.format("active", True).to_html())
    assert data == {"active": "yes"}
    assert meta.parse(data["active"]) is True
    assert meta.parse("on") is True
    assert meta.parse("no") is False


def test_text_input_with_boolean() -> None:
    meta = FieldMeta(type="hidden")
    for value in (True, False):
        html = meta.format("flag", value).to_html()
        assert submitted_data(html) == {"flag": str(value)}


class RowAttrs(Attrs, total=False):
    id: Annotated[str, ColumnMeta(identifier=True)]
    name: Annotated[str, ColumnMeta()]
    count: Annotated[int, ColumnMeta(kind=FieldMeta(label=None), parser=int)]
    active: Annotated[bool, ColumnMeta(kind=FieldMeta(kind="checkbox", label=None))]
    size: Annotated[int, ColumnMeta(kind=SIZES)]


def test_unchanged_rows_keep_data() -> None:
    rows: list[RowAttrs] = [
        {"id": "a", "name": "", "count": 0, "active": False, "size": 0},
        {"id": "b", "name": "Pen", "count": 3, "active": True, "size": 2},
    ]
    html = Table(*create_rows(rows, spec=RowAttrs)).to_html()
    parsed = ListParser[RowAttrs](FormData(submitted_data(html))).validate()
    assert [{"active": False, **row} for row in parsed] == [
        {key: value for key, value in row.items() if key != "name"} for row in rows
    ]


def test_cells_are_below_their_headers() -> None:
    class PersonAttrs(Attrs, total=False):
        name: Annotated[str, ColumnMeta()]
        email: Annotated[str, ColumnMeta()]
        age: Annotated[int, ColumnMeta()]

    people: list[PersonAttrs] = [
        {"age": 0, "name": "Joe", "email": "joe@example.com"},
        {"name": "Jane", "age": 42},
        {},
    ]
    head, *rows = create_rows(people, spec=PersonAttrs)
    assert head.children == ("Name", "Email", "Age")
    assert [row.children for row in rows] == [
        ("Joe", "joe@example.com", 0),
        ("Jane", "", 42),
    ]


def test_rows_without_id_column() -> None:
    rows: list[RowAttrs] = [{"name": "Pen", "id": "a", "count": 0}]
    head, *body = create_rows(rows, spec=RowAttrs, include_id_column=False)
    (row,) = body
    assert head.children == ("Name", "Count", "Active", "Size")
    assert row.children[0] == "Pen"
    # The id is still a part of the field names
    assert submitted_data(row.to_html()) == {"count:id:a": "0"}


def test_parser_of_field_wins_over_parser_of_column() -> None:
    assert ColumnMeta(kind=FieldMeta(parser=int), parser=float).parse("1") == 1
    assert ColumnMeta(kind=FieldMeta(), parser=int).parse("1") == 1
    assert ColumnMeta(parser=int).parse("1") == 1
    assert ColumnMeta().parse("1") == "1"
