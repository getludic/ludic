"""Tests of the warnings about values that browsers do not accept in an input."""

import subprocess
import sys
import warnings
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Annotated, Any, override

import pytest

from ludic import Attrs, Component, NoAttrs
from ludic.base import BaseElement
from ludic.catalog.forms import FieldMeta, Form, InputField, create_fields
from ludic.checks import InputValueWarning, check_attributes
from ludic.html import div, form, input
from ludic.types import NoChildren, Safe

NOW = datetime(2026, 1, 31, 13, 45)


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def get_messages(create: Callable[[], BaseElement]) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        create().to_html()
    caught = [item for item in caught if item.category is InputValueWarning]
    assert all(item.filename == __file__ for item in caught)
    return [str(item.message) for item in caught]


def get_value_messages(type_: Any, value: Any) -> list[str]:
    return get_messages(lambda: input(type=type_, value=value))


@pytest.mark.parametrize(
    ("type_", "values"),
    [
        ("date", [NOW.date(), "2024-02-29", "0001-01-01", "20260-01-01"]),
        ("time", [NOW.time(), "13:45", "13:45:01.123", "00:00"]),
        ("datetime-local", [NOW, "2026-01-31T13:45", "2026-01-31 13:45:01.5"]),
        ("month", ["2026-01", "2026-12"]),
        ("week", ["2026-W01", "2026-W53"]),
        ("number", [0, -5, 1.5, 1e22, 1e-7, Decimal("1.10"), "-.5", "1E+3"]),
        ("range", [0, 150, "1.5"]),
        ("color", ["#ff0000", "#F00", "#ff000080", "red", "rgb(1 2 3)", "var(--x)"]),
        ("text", [NOW.replace(tzinfo=UTC), "1,5"]),
        ("hidden", [NOW.replace(tzinfo=UTC)]),
        ("email", ["1"]),
    ],
)
def test_right_values(type_: Any, values: list[Any]) -> None:
    for value in values:
        assert get_value_messages(type_, value) == []
        assert get_value_messages(type_.upper(), Safe(value)) == []


@pytest.mark.parametrize(
    ("type_", "values"),
    [
        ("date", [NOW, "2026-02-29", "31.01.2026", "1/31/2026", "0000-00-00", "None"]),
        ("time", [NOW, "1:45", "24:00", "13:45:60", NOW.replace(tzinfo=UTC).timetz()]),
        ("datetime-local", [NOW.date(), "2026-02-30T13:45", NOW.replace(tzinfo=UTC)]),
        ("month", [NOW.date(), "2026-13", "1/2026"]),
        ("week", [NOW.date(), "2025-W53", "2026-W00", "2026-W1"]),
        ("number", ["1,5", "1 000", "+5", "5 kg", float("nan"), float("inf"), "True"]),
        ("range", ["1,5", "nan"]),
        ("color", ["ff0000", "#ff00f", "#1234567"]),
    ],
)
def test_wrong_values(type_: Any, values: list[Any]) -> None:
    for value in values:
        (message,) = get_value_messages(type_, value)
        assert f"type={type_!r} got the value {str(value)!r}." in message


@pytest.mark.parametrize(
    "value",
    [
        *(None, "", True, False, "{{ value }}", "{% now %}", "${value}", "<%= x %>"),
        *("%(day)s", "%s", "[[ day ]]", "__value__", "VALUE", "today", "$1", "#{x}"),
        *("2026-01-{{ day }}", "2026-${month}-01", Safe("{{ value|date:'Y-m-d' }}")),
    ],
)
def test_missing_values_and_placeholders(value: Any) -> None:
    types = ("date", "time", "datetime-local", "month", "week", "number", "color")
    for type_ in (*types, "range"):
        assert get_value_messages(type_, value) == []


def test_input_without_value() -> None:
    assert get_messages(lambda: input(type="date")) == []


def test_t_string() -> None:
    assert get_value_messages("date", t"{NOW:%Y-%m-%d}") == []
    (message,) = get_value_messages("date", t"{NOW:%d.%m.%Y}")
    assert "'31.01.2026'" in message


def test_messages() -> None:
    assert get_messages(
        lambda: input(name="at", type="datetime-local", value=NOW.replace(tzinfo=UTC))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    ) == [
        "input with name='at' and type='datetime-local' got the value "
        "'2026-01-31 13:45:00+00:00'. Browsers show an empty field, and saving the "
        "form deletes the value. Convert it to the time zone of the user and remove "
        "the zone: value.astimezone(zone).replace(tzinfo=None)."
    ]
    for type_, value, end in [
        ("time", time(13, 45, tzinfo=UTC), "of the user and remove the zone."),
        ("time", time(1, 2, 3, 4), ": value.isoformat(timespec='milliseconds')."),
        ("date", NOW, "deletes the value. Write it as '2026-01-31'."),
        ("range", 1e999, "use the middle of the range instead. Write it as '1234.5'."),
    ]:
        (message,) = get_value_messages(type_, value)
        assert message.endswith(end)
    # A text can come from a user, who cannot follow the advice
    for type_, value, start in [
        ("date", "15.1.2026", "deletes the value. Write it as '2026-01-31'."),
        ("color", "ff0000", "Browsers show black instead. Write it as '#ff0000'."),
    ]:
        (message,) = get_value_messages(type_, value)
        end = ' If a user sent it, show what is wrong and set aria_invalid="true".'
        assert message.endswith(start + end)


@pytest.mark.parametrize(
    "attrs",
    [
        *({"aria_invalid": value} for value in (True, "true", "grammar", "spelling")),
        *({"aria-invalid": "true"}, {"attrs": {"aria-invalid": "true"}}),
        {"aria_invalid": t"{'true'}"},
    ],
    ids=str,
)
def test_wrong_value_of_a_field_with_an_error(attrs: dict[str, Any]) -> None:
    """The user typed it, and sees it again to repair it."""
    attrs = {"type": "date", "value": "15.1.2026"} | attrs
    assert get_messages(lambda: input(**attrs)) == []
    if "aria-invalid" not in attrs:  # The catalog knows only the name in Python
        assert get_messages(lambda: InputField(**attrs)) == []


@pytest.mark.parametrize("value", [None, False, "false", ""])
def test_field_that_is_not_wrong(value: Any) -> None:
    attrs: dict[str, Any] = {"type": "date", "value": "15.1.2026"}
    assert get_messages(lambda: input(**attrs, aria_invalid=value))
    assert get_messages(lambda: input(**attrs, attrs={"aria-invalid": value}))


def test_error_of_a_field_in_the_catalog() -> None:
    def create(error: str | None) -> InputField:
        return InputField(name="day", type="date", value="15.1.2026", error=error)

    assert get_messages(lambda: create("Enter a date.")) == []
    assert len(get_messages(lambda: create(None))) == 1


class EventAttrs(Attrs):
    at: Annotated[datetime, FieldMeta(type="datetime-local")]
    day: Annotated[date, FieldMeta(type="date")]


class Event(Component[NoChildren, NoAttrs]):
    @override
    def render(self) -> form:
        return form(input(type="date", value="31.01.2026", aria_label="Day"))


def test_fields_of_the_catalog_and_of_components() -> None:
    event: EventAttrs = {"at": NOW.replace(tzinfo=UTC), "day": NOW}
    (message,) = get_messages(lambda: Form(*create_fields(event, spec=EventAttrs)))
    assert message.startswith("InputField with name='at' and type='datetime-local'")
    (message,) = get_messages(lambda: div(InputField(type="number", value="1,5")))
    assert message.startswith("InputField with type='number' got the value '1,5'")
    assert len(get_messages(Event)) == 1


def test_value_that_fails_is_reported_only_by_the_element() -> None:
    class Broken:
        def __str__(self) -> str:
            raise ValueError("Broken")

    broken: Any = Broken()
    element = input(type="date", value=broken)
    with pytest.raises(ValueError, match="Broken"):
        element.to_html()


def test_nothing_runs_without_checks() -> None:
    check_attributes(False)
    assert get_value_messages("date", "31.01.2026") == []
    code = (
        "import sys, ludic.html as h; h.input(type='date', value='1').to_html();"
        "assert 'ludic.value_checks' not in sys.modules"
    )
    # Without the variable of pytest, which turns the checks on
    subprocess.run([sys.executable, "-c", code], check=True, env={}, cwd=".")  # noqa: S603
