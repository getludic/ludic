"""The parsers of forms read lists, files, enums and literals."""

from enum import Enum, Flag, IntEnum, StrEnum
from io import BytesIO
from typing import Annotated, Any, Literal, NotRequired, TypedDict

import pytest
from fastapi import UploadFile as FastAPIUploadFile
from starlette.datastructures import FormData, UploadFile
from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.catalog.forms import FieldMeta, Form, Option, SelectField, create_fields
from ludic.catalog.tables import ColumnMeta
from ludic.html import input, p
from ludic.web import LudicApp
from ludic.web.parsers import ListParser, Parser, ValidationError

from ..forms import submitted_data

MISSING: Any = object()
# Type checkers do not accept types that are made while the program runs
create_spec: Any = TypedDict
any_parser: Any = Parser
any_list_parser: Any = ListParser


class Color(StrEnum):
    RED = "red"
    ANY = ""


class Size(IntEnum):
    SMALL = 0
    LARGE = 1


class Shape(Enum):
    ROUND = "round"
    FLAT = 2


class Text(str, Enum):  # noqa: UP042
    LONG = "long"


class Access(Flag):
    READ = 1
    WRITE = 2


def read(type_: Any, *values: Any) -> Any:
    spec = create_spec("spec", {"value": type_, "other": str})
    form = FormData([("other", "x"), *(("value", value) for value in values)])
    return any_parser[spec](form).validate().get("value", MISSING)


def read_row(type_: Any, *values: Any) -> Any:
    spec = create_spec("spec", {"value": type_, "other": str})
    names = [("other:_index:0", "x"), *(("value:_index:0", value) for value in values)]
    (row,) = any_list_parser[spec](FormData(names)).validate()
    return row.get("value", MISSING)


def file(name: str = "a.png", content: bytes = b"1") -> UploadFile:
    return UploadFile(BytesIO(content), filename=name, size=len(content))


def FileSize(value: UploadFile) -> Any:
    return value.size


def double(text: str) -> int:
    return int(text) * 2


def test_list() -> None:
    assert read(list[str], "a", "b") == ["a", "b"]
    assert read(list[str], "a") == ["a"]
    assert read(list[str], "") == [""]
    assert read(list[int], "1", "2") == [1, 2]
    assert read(list[Size], "0", "1") == [Size.SMALL, Size.LARGE]
    assert read(list[str] | None, "a") == ["a"]
    assert read(NotRequired[list[str]], "a") == ["a"]
    assert read(Annotated[list[str], FieldMeta(kind="select")], "a", "b") == ["a", "b"]
    assert read(list[Annotated[int, double]], "1", "2") == [2, 4]
    assert read(list[Annotated[int, FieldMeta()]], "1", "2") == [1, 2]

    # Browsers send nothing if nothing is chosen
    assert read(list[str]) == []
    assert read(list[str] | None) is None
    assert read(NotRequired[list[str]]) is MISSING


@pytest.mark.parametrize(
    ("type_", "values"),
    [
        (list[int], ["1", "x"]),
        (list[int], [""]),
        (list[Color], ["red", "blue"]),
        (list[str], ["a", file()]),
        (list[int], ["1", file()]),
        (list[UploadFile], [file(), "a"]),
        (FastAPIUploadFile, ["a"]),
        (FastAPIUploadFile, [file("", b"")]),
        (FastAPIUploadFile | None, []),
        (list[FastAPIUploadFile], [file(), "a"]),
        (list[Annotated[FastAPIUploadFile, FileSize]], [file()]),
        (list[dict[str, str]], ["a"]),
        (UploadFile, ["a"]),
        (UploadFile, [file("", b"")]),
        (UploadFile, []),
        (UploadFile | None, []),
        (Color, ["blue"]),
        (Size, ["", "2", "SMALL"]),
        (Size, []),
        (Literal[1, 2], ["3"]),
        (Literal["a"], ["b"]),
    ],
)
def test_wrong_values(type_: Any, values: list[Any]) -> None:
    with pytest.raises(ValidationError) as error:
        read(type_, *values)
    assert error.value.status_code == 400


@pytest.mark.parametrize(
    "type_",
    [
        *(UploadFile, UploadFile | None, NotRequired[UploadFile], list[UploadFile]),
        *(FastAPIUploadFile, list[FastAPIUploadFile]),
    ],
)
def test_form_without_enctype(type_: Any) -> None:
    """The browser sends only the name of the file, or an empty text."""
    for values in (["a.png"], [""], [file(), "a.png"]):
        with pytest.raises(ValidationError) as error:
            read(type_, *values)
        assert error.value.detail == "value: Choose a file."
        assert error.value.__notes__ == [
            "Could not read 'value' as a file, the form sent a text. "
            'It needs enctype="multipart/form-data".'
        ]


def test_function_for_the_items_and_for_an_empty_text() -> None:
    def fail(text: str) -> Any:
        raise ValidationError("Unknown tag")

    with pytest.raises(ValidationError) as error:
        read(list[Annotated[str, fail]], "a")
    assert error.value.detail == "Unknown tag"
    for type_ in (Shape, Literal["a"]):
        assert read(NotRequired[Annotated[type_, fail]], "") is MISSING
        assert read(Annotated[type_, fail] | None, "") is None
        with pytest.raises(ValidationError):
            read(Annotated[type_, fail], "")


def test_empty_form() -> None:
    class TagsForm(Attrs):
        tags: list[str]

    assert Parser[TagsForm](FormData()).validate() == {"tags": []}


def test_function_of_a_list_gets_the_last_text() -> None:
    assert read(Annotated[list[str], str.split], "a b", "c d") == ["c", "d"]
    with pytest.raises(ValidationError):
        read(Annotated[list[str], str.split])


@pytest.mark.parametrize("cls", [UploadFile, FastAPIUploadFile])
def test_file(cls: Any) -> None:
    photo, empty = file(), file("", b"")
    assert read(cls, photo) is photo
    assert read(cls | None, photo) is photo
    assert read(cls | None, empty) is None
    assert read(NotRequired[cls], empty) is MISSING
    assert read(NotRequired[cls]) is MISSING
    assert read(list[cls], photo, photo) == [photo, photo]
    assert read(list[cls], empty) == []
    assert read(list[cls] | None, photo) == [photo]
    assert read(Annotated[cls, lambda value: value], photo) is photo


@pytest.mark.parametrize("cls", [UploadFile, FastAPIUploadFile])
def test_messages_and_fields_of_a_file(cls: Any) -> None:
    spec = create_spec(
        "spec",
        {
            "photo": Annotated[cls, FieldMeta(type="file")],
            "others": Annotated[list[cls], FieldMeta(type="file")],
        },
    )
    data = FormData([("photo", file("")), ("others", "a.png")])
    with pytest.raises(ValidationError) as error:
        any_parser[spec](data).validate()
    assert error.value.errors == {
        "photo": "Choose a file.",
        "others": "Choose a file.",
    }
    html = Form(*create_fields(data, spec=spec, errors=error.value.errors)).to_html()
    assert html.count('type="file"') == html.count("Choose a file.") == 2
    assert 'enctype="multipart/form-data"' in html


def test_parser_of_a_class() -> None:
    class RowAttrs(Attrs):
        count: int

    class RowParser(Parser[RowAttrs]):
        pass

    class SmallRowParser(RowParser):
        pass

    data = FormData([("count", "1")])
    assert RowParser(data).validate() == {"count": 1}
    assert SmallRowParser(data).validate() == {"count": 1}
    assert Parser(data, spec=RowAttrs).validate() == {"count": 1}
    with pytest.raises(TypeError, match="Could not collect type information"):
        Parser(data).validate()

    app = LudicApp()

    @app.post("/")
    def add(row: RowParser) -> p:
        return p(row.validate()["count"])

    assert TestClient(app).post("/", data={"count": "2"}).text == "<p>2</p>"


@pytest.mark.parametrize(
    "member",
    [*Color, *Size, *Shape, *Text, *Access],
    ids=repr,
)
def test_enum_in_a_page(member: Any) -> None:
    """The text that Ludic writes for a member is read as the same member."""
    html = SelectField(Option("Red", value=member, selected=True), name="x").to_html()
    (text,) = submitted_data(html).values()
    assert submitted_data(input(name="x", value=member).to_html()) == {"x": text}
    for value in (text, str(member.value)):
        for annotation in (type(member), NotRequired[type(member)]):
            assert read(annotation, value) is member
            assert read_row(annotation, value) is member


def test_empty_enum_and_literal() -> None:
    assert read(Shape | None, "") is None
    assert read(NotRequired[Shape], "") is MISSING
    assert read(Literal["a"] | None, "") is None
    assert read(Literal["a", ""] | None, "") == ""


def test_literal() -> None:
    for text, value in [("1", 1), ("a", "a"), ("2", "2")]:
        result = read(Literal[1, 2, "2", "a"], text)
        assert result == value and type(result) is type(value)
        assert read_row(Literal[1, 2, "2", "a"], text) == value


def test_rows_do_not_read_lists() -> None:
    with pytest.raises(ValidationError):
        read_row(list[str], "a")


def test_rows_read_files() -> None:
    photo, empty = file(), UploadFile(BytesIO(), filename="")
    for type_ in (UploadFile, FastAPIUploadFile, UploadFile | None):
        assert read_row(type_, photo) is photo
        assert read_row(Annotated[type_, ColumnMeta()], photo) is photo
    assert read_row(UploadFile | None, empty) is None
    for value in (empty, "a"):
        with pytest.raises(ValidationError) as error:
            read_row(UploadFile, value)
        assert error.value.errors == {"value": "Choose a file."}


def test_created_select_keeps_the_chosen_values() -> None:
    class ShirtAttrs(Attrs):
        color: Annotated[
            Color,
            FieldMeta(
                kind="select", attrs={"options": [{"value": ""}, {"value": "red"}]}
            ),
        ]

    shirt: ShirtAttrs = {"color": Color.RED}
    form = submitted_data(Form(*create_fields(shirt, spec=ShirtAttrs)).to_html())
    assert Parser[ShirtAttrs](FormData(form)).validate() == shirt


def test_parse_returns_texts() -> None:
    spec = create_spec("spec", {"colors": list[str], "color": Color})
    form = FormData([("colors", "a"), ("colors", "b"), ("color", "red")])
    result = any_parser[spec](form).parse()
    assert result == {"colors": "b", "color": "red"}
    assert type(result["color"]) is str


class PhotoForm(Attrs):
    tags: list[str]
    photo: UploadFile
    other: UploadFile | None


def test_files_sent_by_a_browser() -> None:
    app = LudicApp()

    @app.post("/photos")
    async def add_photo(data: Parser[PhotoForm]) -> p:
        photo = data.validate()
        content = await photo["photo"].read()
        return p(
            f"{photo['tags']} {photo['photo'].filename} {len(content)} {photo['other']}"
        )

    def send(photo: str) -> Any:
        parts = [
            ('name="tags"', "a"),
            ('name="tags"', "b"),
            (f'name="photo"; filename="{photo}"', "123" if photo else ""),
            ('name="other"; filename=""', ""),
        ]
        body = "".join(
            f"--x\r\nContent-Disposition: form-data; {head}\r\n"
            + ("Content-Type: image/png\r\n" if "filename" in head else "")
            + f"\r\n{text}\r\n"
            for head, text in parts
        )
        return TestClient(app).post(
            "/photos",
            content=f"{body}--x--\r\n",
            headers={"Content-Type": "multipart/form-data; boundary=x"},
        )

    assert send("a.png").text == "<p>['a', 'b'] a.png 3 None</p>"
    assert send("").status_code == 400
