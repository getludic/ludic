"""Tables, also with fields in their cells."""

import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from copy import copy
from dataclasses import dataclass
from decimal import Decimal
from itertools import islice
from string.templatelib import Template
from typing import Any, ClassVar, Literal, Never, TypeVar, Unpack, cast, override

from ludic.annotations import get_functions
from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs, _OrNone
from ludic.base import BaseElement
from ludic.checks import UnknownAttributeWarning, warn_caller
from ludic.components import Blank, Component, ComponentStrict
from ludic.format import is_expanded, process_template
from ludic.html import a, div, span, style, table, tbody, td, th, thead, tr
from ludic.types import (
    AnyChildren,
    Nested,
    PrimitiveChildren,
    TAttrs,
)
from ludic.utils import get_spec_metadata

from . import shared
from .forms import ChoiceField, FieldMeta, SelectField, select_current
from .utils import change_query, get_heading, get_query, get_text


@dataclass
class ColumnMeta:
    """Class to be used as an annotation for attributes.

    Example:

        class PersonAttrs(Attrs):
            id: str
            name: Annotated[
                str,
                ColumnMeta(label="Full Name"),
            ]
            email: Annotated[
                str,
                ColumnMeta(label="Email"),
            ]
    """

    _is_ludic_meta: ClassVar = True  # See ``ludic.annotations.get_functions``

    identifier: bool = False
    label: str | None = None
    kind: Literal["text"] | FieldMeta = "text"
    parser: Callable[[Any], Any] | None = None

    def format(self, key: str, value: Any) -> Any:
        if isinstance(self.kind, FieldMeta):
            kind = copy(self.kind)
            if kind.label == "auto":
                kind.label = None  # The header of the column has it already
            if self.label and kind.label is None:
                # Screen readers should use the text in the header of the column.
                attrs: Any = dict(kind.attrs or {})
                if kind._needs_aria_label(attrs):
                    kind.attrs = attrs | {"aria_label": self.label}
            return kind.format(key, value)
        return value

    def parse(self, value: Any) -> Any:
        if isinstance(self.kind, FieldMeta):
            if get_functions(self.kind) or not self.parser:
                value = self.kind(value)
        return value if self.parser is None else self.parser(value)

    def __call__(self, value: Any) -> Any:
        return self.parse(value)


def _get_cells(children: Iterable[Any], cell: type[BaseElement]) -> Iterator[Any]:
    """Get the children of a row, in which a t-string is one cell.

    It can also have cells in it, for example ``t"{td('Ann')}{td(42)}"``.
    """
    for child in children:
        if isinstance(child, Template):
            parts = process_template(child, None, True)
            if len(parts) == 1 or any(isinstance(part, td | th) for part in parts):
                yield from parts
            else:
                yield cell(*parts)
        elif is_expanded(type(child)):
            yield from _get_cells(child, cell)
        else:
            yield child


_UNIT = r"(?:[$¢£¤¥₠-⃀%‰]|Kč|kr|zł|Ft|CHF|CZK|DKK|EUR|GBP|HUF|NOK|PLN|SEK|USD)"
_NUMBER = re.compile(
    # With a unit, any separators are clear. A space can be there twice, as in "€ 1 240"
    rf"[-+−]?{_UNIT}\s?[-+−]?\d[\d\s.,'’]*|[-+−]?\d[\d\s.,'’]*{_UNIT}|"
    # Without it, "777 123 456" can be a phone, "10482" a postcode and "3.12." a date
    r"[-+−]?(?:\d+[.,]\d+|\d{1,3}(?:[,'’]\d{3})+|"
    r"\d{1,3}(?:[\s,'’]\d{3})+\.\d+|\d{1,3}(?:[\s.'’]\d{3})+,\d+)"
)
# A date, a time or a number with a word, such as "9 January 2027"
_SHORT = re.compile(r"\W*\d.{0,15}")
_ONE_CELL = (str, int, float, Decimal, BaseElement, type(None))
_MAX_COLUMN = 12
_MAX_ROWS = 200  # Chrome needs six times as long for the list of 3,000 rows
_SPANS = {"colspan", "rowspan"}


def _is_number(cell: object) -> bool | None:
    """Check if a cell is clearly a number, or None if it says nothing."""
    if isinstance(cell, td | th) and len(cell.children) == 1:
        return _is_number(cell.children[0])
    if isinstance(cell, int | float | Decimal):
        return not isinstance(cell, bool)
    text = _get_text(cell)
    # Digits alone can be a postcode, or 910 below 1,830
    says_nothing = re.fullmatch(r"[-+−–—]?\d*", text)
    return None if says_nothing else bool(_NUMBER.fullmatch(text))


def _get_text(cell: object) -> str:
    text = cell.text if isinstance(cell, BaseElement) else cell
    return "" if text is None else str(text).strip()


def _get_span(cell: object) -> int:
    span = str(cell.attrs.get("colspan")) if isinstance(cell, td | th) else ""
    return int(span) if span.isdecimal() else 1


def _find_kinds(rows: Iterable[object]) -> list[str]:
    """Get the classes of columns with numbers, and of those with other short values.

    The first column is 1. A few rows are enough.
    """
    found: dict[int, bool] = {}
    short: dict[int, bool] = {}
    for row in islice(rows, 50):
        column = 1
        for cell in row.children if isinstance(row, TableRow) else ():
            if isinstance(cell, td | th) and cell.attrs.get("rowspan"):
                return []  # The cells of the next rows are in other columns
            span = _get_span(cell)
            # A cell over more columns, such as "Total", says nothing about them
            if span == 1 and found.get(column, True):
                if (is_number := _is_number(cell)) is not None:
                    found[column] = is_number
            if span == 1 and short.get(column, True) and (text := _get_text(cell)):
                short[column] = bool(_SHORT.fullmatch(text))
            column += span
    return [
        f"{'number' if found.get(x) else 'short'}-{x}"
        for x in sorted(found | short)
        if (found.get(x) or short.get(x)) and x <= _MAX_COLUMN
    ]


def _get_headings(rows: tuple[Any, ...], becomes_list: bool | None) -> list[str]:
    """Get the headings of a table that becomes a list, none if it stays a table."""
    is_long = becomes_list is None and len(rows) > _MAX_ROWS + 1
    if is_long or becomes_list is False or not isinstance(rows[0], TableHead):
        return []
    parts = [x.children for x in rows if isinstance(x, BaseElement)]
    elements = [x for row in parts for x in row if isinstance(x, BaseElement)]
    if any(_SPANS & x.attrs.keys() for x in elements):
        return []
    cells = rows[0].children
    texts = [x.text if isinstance(x, BaseElement) else str(x or "") for x in cells]
    # A month and a grid of numbers are read by the position
    is_grid = all(len(x) <= 3 or x.isdecimal() for x in map(str.strip, texts[1:]))
    is_right = becomes_list or len(texts) >= 4 and not is_grid
    return texts if is_right and len(texts) <= _MAX_COLUMN else []


def _write_headings(texts: list[str]) -> Any:
    """Write the headings for CSS, which shows them in front of the values."""
    styles = {}
    for column, text in enumerate(texts[1:], 2):
        if text := text.strip():
            # The space at the end belongs to the escape
            safe = re.sub(r"[^\w ]", lambda x: f"\\{ord(x[0]):x} ", text)
            styles[f"--_ludic-{column}"] = f'"{safe}"'
        else:
            styles |= {f"--_ludic-{column}": "none", f"--_ludic-side-{column}": "0px"}
    return styles


def _get_columns(theme: Any) -> Any:
    """Get the rules of columns with numbers, dates and other short values."""
    columns = range(1, _MAX_COLUMN + 1)
    return {
        tuple(
            f":where(.table > :is(.number-{x}, .short-{x}) > tbody > * > "
            f":nth-child({x}):not([colspan]))"
            for x in columns
        ): {"white-space": "nowrap"},
        # A number would touch the text in the next column
        tuple(
            f".table > .number-{x}:not(.number-{x + 1}) > * > * > :nth-child({x + 1})"
            for x in columns
        ): {"padding-inline-start": theme.sizes.l},
    }


def _get_list(theme: Any) -> Any:
    """Get the rules of a table in a narrow place, where every row is a block."""
    body = ".as-list > table > tbody > tr:not([hidden])"
    head = ".as-list > table > thead > tr"
    small, gap = theme.sizes.xxxxs, theme.sizes.xs
    side = theme.sizes.xxs  # As in a cell, because a table can have a background
    rules = {
        ".as-list > table, .as-list > table > *": {"display": "block"},
        ".as-list > table::before": {"display": "none"},
        # The links that sort are above the list
        head: {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": f"0 {theme.sizes.m}",
            "padding-inline": side,
        },
        f"{head} > *": {"padding": f"{small} 0", "border": 0},
        f"{head} > :not(:has(a, button, input, select))": {"display": "none"},
        body: {
            "display": "block",
            "padding": f"{gap} {side}",
            "border-block-end": shared.get_line(theme),
        },
        f"{body} > :not([hidden])": {
            "display": "flow-root",
            "padding": f"{small} 0",
            "padding-inline-start": "var(--_ludic-side)",
            "border": 0,
            "min-inline-size": 0,
            "overflow-wrap": "anywhere",
            "text-align": "start",
        },
        f"{body} > :empty": {"display": "none"},
        f"{body} > :first-child": {
            "--_ludic-text": "none",
            "padding-inline-start": 0,
            "font-size": "1.1em",
            "font-weight": "bold",
        },
        # At the left of the value, also if one of them has more lines
        f"{body} > ::before": {
            "content": "var(--_ludic-text)",
            "float": "inline-start",
            "box-sizing": "border-box",
            "inline-size": "var(--_ludic-side)",
            "margin-inline-start": "calc(-1 * var(--_ludic-side))",
            "padding-inline-end": gap,
            "color": shared.get_quiet_text(theme, 75),
        },
        **{
            f"{body} > :nth-child({x})": {
                "--_ludic-text": f"var(--_ludic-{x})",
                "--_ludic-side": f"var(--_ludic-side-{x}, 40cqi)",
            }
            for x in range(2, _MAX_COLUMN + 1)
        },
        # Such as a button for more rows, which htmx adds later
        f"{body} > [colspan]": {"--_ludic-text": "none", "--_ludic-side": "0px"},
        f"{body} .form-field > *": {"min-inline-size": 0},
        # The name of a column is above the value if there is no place next to it
        shared.LARGE_TEXTS: {
            (head, body): {"padding-inline": f"min({side}, 1vw)"},
            f"{body} > :not([hidden])": {"padding-inline-start": 0},
            f"{body} > :first-child": {"font-size": "1em"},
            f"{body} > ::before": {
                "display": "block",
                "float": "none",
                "inline-size": "auto",
                "margin-inline-start": 0,
            },
        },
    }
    return {
        ".as-list": {
            "container": "ludic-table / inline-size",
            # Its width where it would be as wide as its content
            "contain-intrinsic-inline-size": "min(32rem, 75vw)",
        },
        "@container ludic-table (width < 30rem)": rules,
    }


def _set_side(cell: Any) -> td | th:
    """Set the side of a cell whose column is not known from its position."""
    side = f"text-align-{'right' if _is_number(cell) else 'left'}"
    if not isinstance(cell, td | th):
        return td(cell, class_=side)
    attrs: Any = dict(cell.attrs)
    own = [attrs.get(name) for name in ("class", "class_", "classes", "style")]
    if "text-align" not in str(own):
        attrs["classes"] = [*(attrs.get("classes") or ()), side]
    return type(cell)(*cell.children, **attrs)


class TableRow(Component[AnyChildren, GlobalAttrs]):
    """A row of a table, whose children are the cells.

    Example usage:

        TableRow("Ann", 42)
        TableRow(th("Total", scope="row"), td(42, class_="total"))
    """

    def __init__(
        self,
        *children: Nested[AnyChildren],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def _expand_children(self, children: tuple[Any, ...]) -> tuple[Any, ...]:
        return tuple(_get_cells(children, td))

    def get_value(self, index: int) -> PrimitiveChildren | None:
        if len(self.children) > index:
            child = self.children[index]
            if isinstance(child, BaseElement):
                return child.text
            if isinstance(child, PrimitiveChildren):
                return child
        return None

    @override
    def render(self) -> tr:
        cells: list[td | th] = []
        is_moved = False
        for child in self.children:
            if is_moved:
                child = _set_side(child)
            elif isinstance(child, td | th):
                is_moved = _get_span(child) > 1
            cells.append(child if isinstance(child, td | th) else td(child))
        return tr(*cells, **self.attrs)


class TableHead(Component[AnyChildren, GlobalAttrs]):
    """Simple component rendering as the HTML ``tr`` element."""

    def __init__(
        self,
        *children: Nested[AnyChildren],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def _expand_children(self, children: tuple[Any, ...]) -> tuple[Any, ...]:
        return tuple(_get_cells(children, th))

    @property
    def header(self) -> tuple[PrimitiveChildren, ...]:
        return tuple(
            child.text if isinstance(child, BaseElement) else str(child)
            for child in self.children
            if self.children
        )

    @override
    def render(self) -> tr:
        return tr(
            *(child if isinstance(child, th) else th(child) for child in self.children),
            **self.attrs,
        )


type Rows = Iterable[Mapping[str, object]]
"""Rows of a table, whose keys are the headings."""

THead = TypeVar("THead", bound=BaseElement, default=TableHead)
TRow = TypeVar("TRow", bound=BaseElement, default=TableRow)


class _TableAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    head_attrs: _OrNone[GlobalAttrs, N]
    body_attrs: _OrNone[GlobalAttrs, N]
    sort: Mapping[str, str] | N
    """Parameters by the headings that sort, such as ``{"Total": "total"}``."""
    url: object | N
    """The address of the current page, such as ``request.url``."""
    empty: AnyChildren | N
    """What is there instead of a table without rows."""
    becomes_list: bool | N
    """Whether it is a list in a narrow place. ``Table`` decides if it is not given."""


def _create_rows(rows: Iterable[Mapping[str, Any]]) -> list[TableHead | TableRow]:
    """Create the heading and the rows from dictionaries."""
    names: dict[str, None] = {}
    for row in rows:
        if row.keys() != names.keys():
            names |= dict.fromkeys(row)
    result: list[TableHead | TableRow] = [TableHead(*map(get_text, names))]
    for row in rows:
        values = [row.get(name) for name in names]
        # A list or a t-string is one cell, but a row would take it for more
        cells: list[Any] = [x if isinstance(x, _ONE_CELL) else td(x) for x in values]
        result.append(TableRow(*cells))
    return result


class TableAttrsOf[T: AttrText](_TableAttrs[T, Never], total=False):
    pass


class TableAttrs(TableAttrsOf[str], total=False):
    pass


class Table(ComponentStrict[THead, *tuple[TRow, ...], TableAttrs]):
    """A component rendering as the HTML ``table`` element.

    Example:

        rows = (TableRow(a(x.id, href=f"/{x.id}"), x.date, x.total) for x in orders)

        Table(
            TableHead("Order", "Date", "Total"),
            *rows,
            sort={"Date": "date", "Total": "total"},
            url=request.url,
            empty="No orders found.",
        )

    A column is on the right if its cells are numbers, or texts that are clearly
    a number, such as "€1,240.00" or "12.5 %". Digits alone, such as "910", can be a
    postcode, so they need such a number in another row. The first 50 rows decide. The
    table has the class ``number-3`` for the third column, so a row that htmx adds later
    fits too. CSS of your own always wins.

    ``TableRow(th("Brakes", colspan=3, scope="rowgroup"))`` is a heading for the rows
    below it.

    In a place narrower than 30rem, such as on a phone, a table with four or more
    columns becomes a list. The first cell of a row is its title, and the others have
    their heading next to them. A table with ``colspan`` or ``rowspan``, with more than
    12 columns or 200 rows, or with only short headings, such as the days of a month,
    stays a table. ``becomes_list`` says it for one table.

    ``sort`` makes links of headings and says the name for the parameter ``sort`` of the
    address, ``-total`` is descending. The links keep other parameters of the ``url``
    except for ``page``. Your handler sorts the rows. ``empty`` is there instead of a
    table without rows.

    If your data are dictionaries already, their keys can be the headings. The heading
    of ``first_name`` is "First name". A row without a key has an empty cell, and rows
    such as ``TableRow(td("Total", colspan=2), 42)`` can follow:

        Table([{"name": "John", "age": 42}, {"name": "Jane", "age": 23}])

    You can also specify different types of header and body:

        Table[PersonHead, PersonRow](
            PersonHead("Name", "Age"),
            PersonRow("John", 42),
        )
    """

    classes = ["table"]
    styles = style.use(
        lambda theme: {
            ".table": {
                "overflow": "auto",
            },
            **shared.get_tables(theme, ".table "),
            tuple(
                f":where(.table > .number-{x} > * > * > :nth-child({x}):not([colspan]))"
                for x in range(1, _MAX_COLUMN + 1)
            ): {
                "text-align": "end",
            },
            **({} if theme.look == "1.6" else _get_columns(theme)),
            # On a phone, inputs would shrink to a few letters, so the table scrolls
            "@media screen and (max-width: 40em)": {
                ".table td .form-field :where(input, select, textarea)"
                ":not([type=checkbox], [type=radio])": {
                    "min-inline-size": "10em",
                },
            },
            **({} if theme.look == "1.6" else _get_list(theme)),
            # Paper cannot scroll, so only the columns that fit would be there
            "@media print": {
                ".table": {
                    "overflow": "visible",
                    "container": "none",
                },
            },
        }
    )

    def __init__(
        self,
        *children: *tuple[THead | Rows, *tuple[TRow, ...]],
        **attrs: Unpack[_TableAttrs[AttrText, None]],
    ) -> None:
        nodes: tuple[Any, ...] = children
        if nodes and not isinstance(nodes[0], BaseElement | str | Template):
            nodes = self._read_rows(*nodes)
        self._init_element(nodes, attrs)
        if len(self.children) > 1 and (sort := attrs.get("sort")):
            for name in sort.keys() - {*self.header, None}:
                warn_caller(
                    f"Table(sort=...) has {name!r}, but there is no such heading. "
                    f"The headings are {', '.join(map(str, self.header))}.",
                    UnknownAttributeWarning,
                )

    @staticmethod
    def _read_rows(rows: Any, *more: Any) -> tuple[Any, ...]:
        """Replace dictionaries with a heading and rows."""
        if isinstance(rows, Mapping) or not isinstance(rows, Iterable):
            raise TypeError(
                f"Table() got one {type(rows).__name__}, but it needs a list of rows, "
                'such as Table([{"Name": "Ann"}]).'
            )
        rows = list(rows)
        if rows and isinstance(rows[0], BaseElement):
            return (*rows, *more)
        for row in rows:
            if not isinstance(row, Mapping):
                raise TypeError(
                    f"Table() got a row of the type {type(row).__name__}. Write a "
                    'dictionary with the headings, such as {"Name": person.name}.'
                )
        return (*_create_rows(rows), *more) if rows else ()

    @property
    def header(self) -> tuple[PrimitiveChildren, ...]:
        if isinstance(self.children[0], TableHead):
            return self.children[0].header
        return ()

    def getlist(self, key: str) -> list[PrimitiveChildren | None]:
        result: list[PrimitiveChildren | None] = []

        for idx, head in enumerate(self.header):
            if key != head:
                continue

            rows: list[TableRow] = cast(list[TableRow], self.children[1:])
            for row in rows:
                if value := row.get_value(idx):
                    result.append(value)

        return result

    def _create_head(self) -> THead | TableHead:
        """Create the row with the headings, with links in the ones that sort."""
        head = self.children[0]
        sort = self.attrs.get("sort")
        if not sort or not isinstance(head, TableHead):
            return head
        if (url := self.attrs.get("url")) is None:
            raise TypeError("Table(sort=...) also needs the address: url=request.url")

        current = dict(get_query(url)).get("sort", "")
        cells: list[AnyChildren] = []
        for cell in head.children:
            text = cell.text if isinstance(cell, BaseElement) else str(cell)
            if key := sort.get(text):
                attrs: Any = {**cell.attrs} if isinstance(cell, th) else {}
                arrow = None
                if current.removeprefix("-") == key:
                    is_descending = current.startswith("-")
                    attrs["aria_sort"] = "descending" if is_descending else "ascending"
                    arrow = span(
                        "\xa0↓" if is_descending else "\xa0↑", aria_hidden="true"
                    )
                target = f"-{key}" if current == key else key
                link = a(text, href=change_query(url, page=None, sort=target))
                cell = th(link, arrow, **attrs)
            cells.append(cell)
        return TableHead(*cells, **head.attrs)

    @override
    def render(self) -> div | Blank[Never]:
        if len(self.children) < 2 and (empty := self.attrs.get("empty")) is not None:
            return div(empty, **self.attrs_for(div))
        if not len(self):
            return Blank()
        attrs = self.attrs_for(table)
        if kinds := _find_kinds(self.children[1:]):
            attrs["classes"] = [*(attrs.get("classes") or ()), *kinds]
        headings = _get_headings(self.children, self.attrs.get("becomes_list"))
        return div(
            table(
                thead(self._create_head(), **(self.attrs.get("head_attrs") or {})),
                tbody(*self.children[1:], **(self.attrs.get("body_attrs") or {})),
                **attrs,
            ),
            classes=["as-list"] if headings else [],
            style=_write_headings(headings) or None,
        )


def create_rows(
    attrs_list: Iterable[TAttrs], spec: type[TAttrs], include_id_column: bool = True
) -> tuple[TableHead, *tuple[TableRow, ...]]:
    """Create table rows from the given attributes.

    Example:

        class PersonAttrs(Attrs):
            id: Annotated[int, ColumnMeta(identifier=True)]
            name: Annotated[str, ColumnMeta(label="Full Name")]
            email: Annotated[str, ColumnMeta(label="Email")]

        people = [
            {"id": 1, "name": "John Doe", "email": "john@j.com"},
            {"id": 2, "name": "Jane Smith", "email": "jane@s.com"},
        ]
        rows = create_rows(people, spec=PersonAttrs)

        table = Table(*rows)

    Args:
        attrs_list (Iterable[TAttrs]): The rows, for example ``people.values()``.
        spec (type[TAttrs]): The specification of the attributes.

    With ``kind=FieldMeta(...)``, a cell has a field. Its label is the header of the
    column, which only screen readers get again. A ``label`` of the field is visible.

    A key which is missing in a row has an empty cell. A select in a row without
    a value starts with an empty option, and a value that is not offered is added, so
    saving the table does not change the row.

    Returns:
        tuple[TableHead, *tuple[TableRow, ...]]: list of table rows including header.
    """
    metadata = get_spec_metadata(spec, ColumnMeta)  # type: ignore[arg-type]

    ids = [key for key, meta in metadata.items() if meta.identifier]
    id_name = ids[-1] if ids else "_index"
    # The cells follow the order of the headers, not the order of the row.
    columns = {
        key: meta
        for key, meta in metadata.items()
        if include_id_column or not meta.identifier
    }
    headers = [meta.label or get_heading(key) for key, meta in columns.items()]

    rows: list[TableRow] = []
    for index, row in enumerate(attrs_list):
        attrs: dict[str, Any] = dict(row)
        cells: list[AnyChildren] = []
        for key, meta in columns.items():
            cell: Any = ""
            if key in attrs:
                name = f"{key}:{id_name}:{attrs.get(id_name, str(index))}"
                cell = meta.format(name, attrs[key])
                if isinstance(cell, SelectField | ChoiceField):
                    select_current(cell, attrs[key])
            cells.append(cell)
        if not columns.keys().isdisjoint(attrs):
            rows.append(TableRow(*cells))

    return TableHead(*headers), *rows
