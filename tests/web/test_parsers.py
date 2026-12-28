import builtins
import subprocess
import sys
from typing import Annotated, Any, Literal, TypedDict

import pytest
from starlette.datastructures import FormData

from ludic.catalog.forms import FieldMeta
from ludic.web.parsers import ListParser, Parser, ValidationError


def parse_bool(value: Literal["on", "off"]) -> bool:
    return True if value == "on" else False


class Example(TypedDict):
    sample_str: Annotated[str, FieldMeta()]
    sample_int: Annotated[int, FieldMeta(parser=int)]
    sample_bool: Annotated[bool, FieldMeta(parser=parse_bool)]


class ExampleOptional(TypedDict, total=False):
    sample_optional: Annotated[str, FieldMeta()]


class InvalidExample(TypedDict):
    sample_invalid: Annotated[dict[str, int], FieldMeta()]  # missing parser


def test_parse_form_data() -> None:
    data = FormData({"sample_str": "test", "sample_int": "10", "sample_bool": "on"})
    assert Parser[Example](data).validate() == Example(
        sample_str="test",
        sample_int=10,
        sample_bool=True,
    )


class PlainExample(TypedDict):
    name: str
    tags: Annotated[str, FieldMeta()]
    count: Annotated[int, int]


def test_parse_form_data_without_annotated() -> None:
    data = FormData({"name": "test", "tags": "a,b", "count": "3", "other": "x"})
    assert Parser[PlainExample](data).validate() == PlainExample(
        name="test", tags="a,b", count=3
    )
    data = FormData(
        {"name:_index:0": "first", "tags:_index:0": "", "count:_index:0": "1"}
    )
    assert ListParser[PlainExample](data).validate() == [
        PlainExample(name="first", tags="", count=1)
    ]


def test_parse_invalid_form_data() -> None:
    data = FormData({"sample_str": "test", "sample_int": "10a", "sample_bool": "on"})
    with pytest.raises(ValidationError):
        _ = Parser[Example](data).validate()


def test_parse_invalid_example() -> None:
    data = FormData({"sample_invalid": "10"})
    with pytest.raises(ValidationError):
        _ = Parser[InvalidExample](data).validate()


def test_parse_empty_valid() -> None:
    data = FormData({})
    assert Parser[ExampleOptional](data).validate() == {}


def test_parse_list_form_data() -> None:
    data = FormData(
        {
            "sample_str:_index:0": "test2",
            "sample_int:_index:0": "90",
            "sample_bool:_index:0": "off",
            "sample_str:_index:1": "test1",
            "sample_int:_index:1": "10",
            "sample_bool:_index:1": "on",
        }
    )
    assert ListParser[Example](data).validate() == [
        Example(
            sample_str="test2",
            sample_int=90,
            sample_bool=False,
        ),
        Example(
            sample_str="test1",
            sample_int=10,
            sample_bool=True,
        ),
    ]


def test_parse_list_with_unknown_identifier() -> None:
    data = FormData({"sample_str:is_admin:1": "test"})
    with pytest.raises(ValidationError, match="Unknown identifier"):
        ListParser[Example](data).parse()


def test_parse_list_invalid_form_data() -> None:
    data = FormData(
        {
            "sample_str:_index:0": "test2",
            "sample_int:_index:0": "90abc",
            "sample_bool:_index:0": "off",
        }
    )
    with pytest.raises(ValidationError):
        _ = ListParser[Example](data).validate()


def test_parse_list_invalid_example() -> None:
    data = FormData({"sample_invalid:_intex:0": "10"})
    with pytest.raises(ValidationError):
        _ = ListParser[InvalidExample](data).validate()


def test_parse_list_empty_invalid() -> None:
    data = FormData({"sample_str": "10"})
    with pytest.raises(ValidationError):
        _ = ListParser[Example](data).validate()


def test_parse_list_empty_valid() -> None:
    data = FormData({})
    assert ListParser[ExampleOptional](data).validate() == []


def test_module_can_be_imported_without_typeguard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "typeguard":
            raise ImportError("No module named 'some_module'")
        return real_import(name, *args, **kwargs)

    real_import = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", fake_import)
    monkeypatch.delitem(sys.modules, "typeguard", raising=False)
    monkeypatch.delitem(sys.modules, "ludic.web.parsers")

    from ludic.web.parsers import TypeCheckError, check_type

    with pytest.warns(UserWarning, match="install typeguard"):
        assert check_type(1, int) == 1
    assert TypeCheckError is TypeError


def test_typeguard_is_imported_when_it_is_needed() -> None:
    code = "import sys, ludic.web.parsers; assert 'typeguard' not in sys.modules"
    subprocess.run([sys.executable, "-c", code], check=True)  # noqa: S603

    import typeguard

    from ludic.web import parsers

    assert parsers.TypeCheckError is typeguard.TypeCheckError
    with pytest.raises(AttributeError, match="has no attribute 'missing'"):
        _ = parsers.missing
