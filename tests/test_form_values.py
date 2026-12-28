"""Forms created from data must show the data and must not change it when saved."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal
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


@pytest.mark.parametrize(
    ("type_", "value", "text"),
    [
        ("number", 3, "3"),
        ("number", 1.5, "1.5"),
        ("number", Decimal("1.10"), "1.10"),
        ("range", 7, "7"),
        ("date", date(2026, 1, 2), "2026-01-02"),
        ("date", datetime(2026, 1, 2, 3, 4), "2026-01-02"),
        ("time", time(3, 4), "03:04:00"),
        ("time", time(3, 4, 5, 120999), "03:04:05.120"),
        ("datetime-local", datetime(2026, 1, 2, 3, 4), "2026-01-02T03:04:00"),
        (
            "datetime-local",
            datetime(2026, 1, 2, 3, 4, 5, 120999),
            "2026-01-02T03:04:05.120",
        ),
        ("month", "2026-01", "2026-01"),
        ("week", "2026-W01", "2026-W01"),
        ("color", "#ff0000", "#ff0000"),
        ("url", "https://example.com/?a=1&b=2", "https://example.com/?a=1&b=2"),
        ("tel", "+420 123", "+420 123"),
        ("search", "a b", "a b"),
        # Other types show the value as it is
        ("text", datetime(2026, 1, 2, 3, 4, 5, 6), "2026-01-02 03:04:05.000006"),
        ("hidden", time(3, 4, 5, 6), "03:04:05.000006"),
    ],
)
def test_values_that_browsers_accept(type_: Any, value: Any, text: str) -> None:
    html = FieldMeta(type=type_).format("x", value).to_html()
    assert f'type="{type_}"' in html
    assert submitted_data(html) == {"x": text}


def test_step_of_numbers() -> None:
    """Without it, a field with 1.5 accepts 2.5 but not 1.75."""
    for value in (1.5, Decimal("1.10")):
        for type_ in ("number", "range"):
            html = FieldMeta(type=type_).format("x", value).to_html()
            assert 'step="any"' in html
        html = FieldMeta(type="number", attrs={"step": 5}).format("x", value).to_html()
        assert 'step="5"' in html
        assert "step" not in FieldMeta().format("x", value).to_html()
    assert "step" not in FieldMeta(type="number").format("x", 1).to_html()


def test_numbers_and_dates_in_a_form() -> None:
    class EventAttrs(Attrs):
        seats: Annotated[int, FieldMeta(type="number")]
        price: Annotated[Decimal, FieldMeta(type="number")]
        day: Annotated[date, FieldMeta(type="date")]
        opens: Annotated[time, FieldMeta(type="time")]
        starts: Annotated[datetime, FieldMeta(type="datetime-local")]

    event: EventAttrs = {
        "seats": 3,
        "price": Decimal("1.10"),
        "day": date(2026, 1, 2),
        "opens": time(3, 4),
        "starts": datetime(2026, 1, 2, 3, 4, 5, 120000),
    }
    form = submitted_data(Form(*create_fields(event, spec=EventAttrs)).to_html())
    assert Parser[EventAttrs](FormData(form)).validate() == event


def test_time_zone_is_not_removed() -> None:
    """The browser shows an empty field, but another time would be wrong."""
    value = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    html = FieldMeta(type="datetime-local").format("x", value).to_html()
    assert submitted_data(html) == {"x": "2026-01-02T03:04:00+00:00"}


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
