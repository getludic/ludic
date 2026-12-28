"""The values in ``FieldMeta(type=...)`` must be the ones that browsers accept."""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Annotated, Any

import pytest
from starlette.datastructures import FormData

from ludic.attrs import Attrs
from ludic.catalog.forms import FieldMeta, Form, create_fields
from ludic.web.parsers import Parser

from .forms import submitted_data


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
