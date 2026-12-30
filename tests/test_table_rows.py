"""Numbers on the right, headings that sort, and rows from dictionaries."""

import re
import warnings
from datetime import date
from decimal import Decimal
from typing import Any, cast

import pytest
from starlette.datastructures import URL

from ludic.base import BaseElement
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.catalog.utils import change_query, get_query
from ludic.checks import UnknownAttributeWarning, check_attributes
from ludic.html import b, td, th, tr
from ludic.styles.collect import format_styles, from_components
from ludic.styles.themes import LightTheme

from .styles.cascade import match, parse_html


def get_rows(table: Table) -> list[str]:
    return re.findall("<tr>(.*?)</tr>", table.to_html())


def test_keys_are_the_headings() -> None:
    rows: list[Any] = [{"Name": "<Ann>", "City": "Brno"}, {"Age": 7, "Name": b("Joe")}]
    expected = [
        "<th>Name</th><th>City</th><th>Age</th>",
        "<td>&lt;Ann&gt;</td><td>Brno</td><td></td>",
        "<td><b>Joe</b></td><td></td><td>7</td>",
    ]
    assert get_rows(Table(rows)) == expected
    assert get_rows(Table(tuple(rows))) == expected
    assert get_rows(Table(row for row in rows)) == expected


def test_names_in_python_become_texts() -> None:
    keys = ["first_name", "total", "E-mail", "VAT", "firstName", "in stock", "a-b", ""]
    table = Table([dict.fromkeys(keys, "x")], sort={"First name": "name"}, url="/")
    shown = ("First name", "Total", "E-mail", "VAT", "firstName", "in stock", "a-b", "")
    assert table.header == shown
    assert '<a href="/?sort=name">First name</a>' in table.to_html()


def test_every_value_is_one_cell() -> None:
    values = [["x", b("y")], t"{b('x')}y", (x for x in "xy"), None, "", 0, False]
    html = Table([{"A": value, "B": "end"} for value in values]).to_html()
    assert html.count("<td") == 2 * len(values)
    assert "<td>x<b>y</b></td>" in html and "<td><b>x</b>y</td>" in html
    own = td("x", colspan=2)
    assert get_rows(Table([{"A": own}]))[1] == '<td colspan="2">x</td>'


def test_rows_can_follow() -> None:
    table = Table([{"Name": "Ann", "Total": 5}], TableRow("Sum", 5), id="x")
    assert '<table id="x" class="number-2">' in table.to_html()
    assert get_rows(table)[2] == "<td>Sum</td><td>5</td>"
    assert table.header == ("Name", "Total")
    assert table.getlist("Total") == [5, 5]


def test_rows_written_by_hand_are_the_same_as_before() -> None:
    html = (
        '<div class="table"><table><thead><tr><th>A</th></tr></thead>'
        "<tbody><tr><td>x</td></tr></tbody></table></div>"
    )
    assert Table(TableHead("A"), TableRow("x")).to_html() == html
    items: Any = (x for x in (TableHead("A"), TableRow("x")))
    assert Table(items).to_html() == html
    assert "<tbody></tbody>" in Table(TableHead("A")).to_html()


NUMBERS = [
    *(7, -1.5, Decimal("1240.00"), "€1,240.00", "€ 5", "12.5 %", "+12.5%", "100%"),
    *("1 240 Kč", "1\xa0240\xa0Kč", "1.240,50 €", "-€3.10", "−3.5", "5 EUR", "USD 5"),
    *("12.50", "1,240", "1,240,000.5", "1 240,50", "1.240.000,50", " 3.5 ", "1'240"),
]
TEXTS = [
    *(True, "+420 777 123 456", "777 123 456", "555-0100", "555.123.4567"),
    *("(020) 7946 0958", "2026-12-03", "3.12.2026", "3 Dec 2026", "12/3", "3.12."),
    *("12:30", date(2026, 12, 3), "120 00", "BS1 4QA", "#10482"),
    *("3 of 20", "2 ×", "5 May", "10 AM", "192.168.100.200", "5–10"),
    *("1.2.3", "€", "%", "--", "Kč", "A4", "1e5", "free", "$5 off"),
]


SELECTORS = [
    line.partition(" { ")[0]
    for line in format_styles(from_components(Table)).splitlines()
    if ".number-" in line and "text-align: end;" in line
]


def get_right(html: str) -> list[str]:
    """Get the texts of the cells that a browser shows on the right."""
    result = []
    for node in parse_html(html).walk():
        side = re.search("text-align-(right|left)", node.attrs.get("class", ""))
        found = any(match(node, selector) for selector in SELECTORS)
        if side[1] == "right" if side else found:
            result.append(node.text)
    return result


def test_no_rule_is_stronger_than_the_side_of_numbers() -> None:
    css = format_styles(from_components(Table)).splitlines()
    sides = [
        line for line in css if " text-align: " in line and "!important" not in line
    ]
    of_tables = [line for line in sides if ".table" in line]
    assert len(of_tables) == 13
    assert "text-align: start" in of_tables[0]
    assert all(line.startswith(":where(") for line in of_tables)


@pytest.mark.parametrize("value", NUMBERS)
def test_numbers_are_on_the_right(value: Any) -> None:
    rows = [{"A": "a", "x": x} for x in (value, None, "", "-", "–", " — ")]
    assert Table(rows).to_html().count("number-2") == 1
    assert len(get_right(Table(rows).to_html())) == 7
    assert "number-1" in Table(TableHead("A"), TableRow(b(value))).to_html() or (
        not isinstance(value, str)
    )


@pytest.mark.parametrize("value", TEXTS)
def test_other_texts_stay_on_the_left(value: Any) -> None:
    assert "number" not in Table([{"x": value}]).to_html()
    assert "number" not in Table([{"x": 7}, {"x": value}]).to_html()
    assert "number" not in Table([{"x": value}, {"x": 7}]).to_html()
    assert "number" not in Table([{"x": ""}, {"x": "-"}]).to_html()


@pytest.mark.parametrize("digits", ["910", "10482", "007", "-5", b("7")])
def test_digits_alone_are_a_number_only_next_to_one(digits: Any) -> None:
    assert "number" not in Table([{"x": digits}, {"x": "12"}]).to_html()
    assert "number" not in Table([{"x": digits}, {"x": "A4"}, {"x": 7}]).to_html()
    for number in ("1,830", "€5", 7):
        for values in ([digits, number], [number, digits]):
            assert "number-1" in Table([{"x": x} for x in values]).to_html()


def test_a_row_alone_fits_its_table() -> None:
    """As when htmx swaps one row, or adds one."""
    rows = [
        TableRow("Bowl", 2, td(t"€{'12.00'}")),
        TableRow("Cup", td(), "–"),
        TableRow(td("Total", colspan=2), b("€24.00")),
    ]
    html = Table(TableHead("Item", "Count", "Price"), *rows).to_html()
    assert html.count('class="number-2 number-3"') == 1
    assert get_right(html) == ["Count", "Price", "2", "€12.00", "", "–", ""]
    assert "€24.00" in html[html.index("text-align-right") :]

    alone = TableRow("Vase", 5, "€7.00").to_html()
    assert alone == "<tr><td>Vase</td><td>5</td><td>€7.00</td></tr>"
    assert get_right(html.replace(rows[0].to_html(), alone))[2:4] == ["5", "€7.00"]


def test_cells_after_a_wide_one_know_their_side() -> None:
    row = TableRow(1, td("Total", colspan=2), 7, "x", td("€5", class_="sum", id="a"))
    assert get_right(row.to_html()) == ["7", "€5"]
    # The fifth cell of the last row is in the sixth column, not in the fifth
    last = TableRow(1, td("Total", colspan=2), 7, 8, "x")
    cells = [TableRow("a", "b", "c", "d", 5, "f"), last]
    html = Table(TableHead(*"ABCDEF"), *cells).to_html()
    assert get_right(html) == ["E", "5", "7", "8"]
    own = [td(1, class_="text-align-center"), td(1, style={"text-align": "center"})]
    assert get_right(TableRow(td(colspan=2), *own).to_html()) == []
    assert TableRow(td("x", colspan=1), 1).to_html().count("text-align") == 0


def test_tables_inside_are_separate() -> None:
    inside = Table(TableHead("A"), TableRow("x"))
    html = Table(TableHead("N", "T"), TableRow(1, inside)).to_html()
    assert get_right(html) == ["N", "1"]


def test_only_clear_tables() -> None:
    # The first cell of the second row is in the second column
    rows = [TableRow(td("x", rowspan=2), 1), TableRow(2)]
    assert "number" not in Table(TableHead("A", "B"), *rows).to_html()
    many = Table(TableHead(*range(20)), TableRow(*range(20))).to_html()
    assert "number-12" in many and "number-13" not in many


def test_first_rows_decide() -> None:
    rows: list[Any] = [TableRow(1)] * 50 + [TableRow("x")]
    assert "number-1" in Table(TableHead("A"), *rows).to_html()
    assert "number" not in Table(TableHead("A"), *rows[1:]).to_html()


def test_long_texts_are_fast() -> None:
    for text in ("1" * 50_000, "1 " * 50_000, "1,000" * 10_000, " " * 50_000):
        Table([{"x": f"{text}x"}]).to_html()


def sort_by(url: object, **attrs: Any) -> str:
    rows = [{"Date": "3 Dec", "Total": 5}]
    return get_rows(
        Table(rows, sort={"Date": "date", "Total": "total"}, url=url, **attrs)
    )[0]


def test_headings_sort() -> None:
    assert sort_by("/orders?q=a%26b&tag=1&tag=2&page=3#x") == (
        '<th><a href="/orders?q=a%26b&amp;tag=1&amp;tag=2&amp;sort=date">Date</a></th>'
        '<th><a href="/orders?q=a%26b&amp;tag=1&amp;tag=2&amp;sort=total">'
        "Total</a></th>"
    )
    up = sort_by(URL("http://evil.com/orders?sort=total&empty="))
    assert 'aria-sort="ascending"' in up and up.count("aria-sort") == 1
    assert 'href="/orders?empty=&amp;sort=-total"' in up and "↑</span>" in up
    down = sort_by("/orders?sort=-total")
    assert 'aria-sort="descending"' in down and "↓</span>" in down
    assert 'href="/orders?sort=total"' in down
    # A value from somebody else is only a text
    assert "aria-sort" not in sort_by("/?sort=<x>") and "<x>" not in sort_by("/?a=<x>")


def test_unknown_heading_in_sort_is_reported() -> None:
    rows = [{"total": 5}]
    was_on = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    try:
        with pytest.warns(UnknownAttributeWarning, match="'Totl', but there is no"):
            Table(rows, sort={"Totl": "total", "Total": "total"}, url="/")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            Table([], sort={"Totl": "total"}, url="/").to_html()
            Table(TableHead("A"), sort={"Totl": "total"}, url="/").to_html()
            Table(TableHead(b("A")), TableRow(1), sort={"A": "a"}, url="/").to_html()
    finally:
        check_attributes(was_on)


def test_headings_written_by_hand_sort() -> None:
    html = Table(
        TableHead("Name", th("Age", id="age"), id="head"),
        TableRow("Ann", 7),
        sort={"Age": "age"},
        url="?sort=age",
    ).to_html()
    assert '<th id="age" aria-sort="ascending">' in html
    assert '<a href="?sort=-age">Age</a>' in html


def test_empty_table() -> None:
    assert Table([]).to_html() == ""
    assert Table(iter(())).to_html() == ""
    assert "<td" not in Table([{}]).to_html()
    empty = Table([], TableRow("Total", 0), empty=t"No {b('orders')}.", id="list")
    assert empty.to_html() == '<div id="list" class="table">No <b>orders</b>.</div>'
    assert "Nobody." in Table(TableHead("A"), empty="Nobody.").to_html()
    assert "Nobody." not in Table([{"A": 1}], empty="Nobody.").to_html()


@pytest.mark.parametrize(
    ("create", "message"),
    [
        (lambda x: Table(cast(Any, {"A": 1})), "got one dict"),
        (lambda x: Table([x]), "a row of the type object"),
        (lambda x: Table(cast(Any, [("Ann", 7)])), "a row of the type tuple"),
        (lambda x: Table([{"A": 1}], sort={"A": "a"}).to_html(), "url=request.url"),
    ],
)
def test_likely_mistakes_say_what_to_write(create: Any, message: str) -> None:
    with pytest.raises(TypeError, match=message):
        create(object())


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("", "?x=1"),
        ("?x=5&page=2", "?page=2&x=1"),
        ("http://a.b", "?x=1"),
        ("https://a.b:80/c/?d", "/c/?d=&x=1"),
        ("http://a.b//evil.com/c", "/evil.com/c?x=1"),
        ("//evil.com/c", "/evil.com/c?x=1"),
        ("/\\evil.com", "/evil.com?x=1"),
        ("/a?next=http://b.c/d", "/a?next=http%3A%2F%2Fb.c%2Fd&x=1"),
        ("/a?q=%C4%8D+%2B#c?x=2", "/a?q=%C4%8D+%2B&x=1"),
        # Browsers leave out a tab and a new line, and spaces at the start
        ("http://a.b/\t/evil.com", "/evil.com?x=1"),
        ("/\n/evil.com", "/evil.com?x=1"),
        ("/\r\\evil.com", "/evil.com?x=1"),
        (" //evil.com", "/evil.com?x=1"),
        ("\x00\x1f //evil.com", "/evil.com?x=1"),
        ("https:\\\\evil.com/c", "/c?x=1"),
        ("https:evil.com/c", "/c?x=1"),
        (" ht\ttp:///evil.com/c", "/c?x=1"),
        ("a-b://evil.com//evil.com", "/evil.com?x=1"),
        ("javascript:alert(1)//", "/?x=1"),
        # Everything else stays the same address
        ("/a%2Fb/%C4%8D/100%25", "/a%2Fb/%C4%8D/100%25?x=1"),
        ("/%09/evil.com", "/%09/evil.com?x=1"),
        ("/čaj/a:b;c=1,2/~x@y", "/čaj/a:b;c=1,2/~x@y?x=1"),
        ('/a b/"<\\', "/a%20b/%22%3C%5C?x=1"),
        # A relative address stays relative, but never becomes one with a scheme
        ("orders", "orders?x=1"),
        ("../orders/7?x=2", "../orders/7?x=1"),
        (" \torders", "orders?x=1"),
        (" \t\x01https://evil.com/c", "/c?x=1"),
        ("https:https://evil.com", "/evil.com?x=1"),
        ("\xa0https://evil.com", "%C2%A0https://evil.com?x=1"),
        ("čhttps://evil.com", "čhttps://evil.com?x=1"),
    ],
)
def test_change_query(url: str, expected: str) -> None:
    assert change_query(url, x=1) == expected


def test_change_query_leaves_out() -> None:
    assert change_query("/a?b=1&c=2&b=3", b=None) == "/a?c=2"
    assert get_query("/a?b=1&b=&c") == [("b", "1"), ("b", ""), ("c", "")]


def test_heading_of_a_row() -> None:
    row = TableRow(th("Total", scope="row"), 42)
    assert row.to_html() == '<tr><th scope="row">Total</th><td>42</td></tr>'
    html = Table([{"Name": "A", "x": 1, "Sum": 2}], row).to_html()
    assert '<th scope="row">Total</th>' in html
    # After a cell over more columns, the side of the next ones is not known
    wide = TableRow(th("Total", colspan=2), th(42), 7).to_html()
    assert wide == (
        '<tr><th colspan="2">Total</th><th class="text-align-right">42</th>'
        '<td class="text-align-right">7</td></tr>'
    )


def test_keys_that_are_not_texts() -> None:
    rows: Any = [{None: "a", 2026: "b", 1.5: "c", True: "d"}]
    heads = "<th></th><th>2026</th><th>1.5</th><th>True</th>"
    assert heads in Table(rows).to_html().replace(' class="right"', "")


ROW = ("Mill side", "Ann", "Joe", "Eve")
HEADS = ("Route", "Mon 9 Nov", "Tue 10 Nov", "Wed 11 Nov")


def is_list(*rows: Any, **attrs: Any) -> bool:
    return 'class="as-list table"' in Table(*rows, **attrs).to_html()


def test_wide_tables_become_a_list() -> None:
    head, row = TableHead(*HEADS), TableRow(*ROW)
    assert is_list(head, row)
    assert is_list([dict(zip(HEADS, ROW, strict=True))])
    assert is_list(head)  # The rows can come later
    assert is_list(head, row, becomes_list=None)
    assert not is_list(head, row, becomes_list=False)
    # The class and the attributes stay where they were
    assert '<table id="x" class="a">' in Table(head, row, id="x", class_="a").to_html()


def test_position_can_be_the_meaning() -> None:
    row = TableRow(*ROW)
    three = TableHead(*HEADS[:3]), TableRow(*ROW[:3])
    month = TableHead("Week", "Mon", "Tue", "Wed", "Thu"), TableRow(45, 1, 2, 3, 4)
    years = TableHead("Country", 2024, 2025, 2026), row
    for table in (three, month, years):
        assert not is_list(*table)
        assert is_list(*table, becomes_list=True)

    head = TableHead(*HEADS)
    for wrong in (
        (head, row, TableRow(td("Total", colspan=3), 7)),
        (head, TableRow(td("a", rowspan=2), 1, 2, 3), TableRow(1, 2, 3)),
        (head, tr(td("x", colspan=4))),
        (TableHead(th("A", colspan=2), "Name", "Colour", "Size"), row),
        (TableHead(*(f"Column {x}" for x in range(13))), TableRow(*range(13))),
    ):
        assert not is_list(*wrong) and not is_list(*wrong, becomes_list=True)


def test_rows_of_a_list_have_nothing_more() -> None:
    rows = [TableRow(*ROW)] * 3
    table = Table(TableHead(*HEADS), *rows).to_html()
    body = table[table.index("<tbody>") :]
    assert body == f"<tbody>{rows[0].to_html() * 3}</tbody></table></div>"


def test_headings_of_a_list_are_texts() -> None:
    hostile = """x"; } </style><script>alert(1)</script> \\ ' /* \n \0 & {"""
    head = TableHead("A", hostile, t"{b('Total')} čž", "", " ", "url(x)")
    [node] = [
        x
        for x in parse_html(Table(head, TableRow(*"abcdef")).to_html()).walk()
        if "as-list" in x.attrs.get("class", "")
    ]
    styles = dict(x.split(":", 1) for x in node.attrs["style"].rstrip(";").split(";"))
    # Everything that is not a letter, a digit or a space is an escape in a string. The
    # space after it belongs to it, so a browser does not take one of the text.
    text = styles.pop("--_ludic-2")
    assert re.fullmatch(r'"(?:[\w ]|\\[0-9a-f]+ )*"', text)
    read = re.sub(r"\\([0-9a-f]+) ", lambda x: chr(int(x[1], 16)), text[1:-1])
    assert read == hostile
    assert styles == {
        "--_ludic-3": '"Total čž"',
        **{"--_ludic-4": "none", "--_ludic-side-4": "0px"},
        **{"--_ludic-5": "none", "--_ludic-side-5": "0px"},
        "--_ludic-6": r'"url\28 x\29 "',
    }


def test_list_wins_over_a_look_but_not_over_the_application() -> None:
    block = "@container ludic-table (width < 30rem)"
    for look in ("blueprint", "board", "label", "newspaper", "pebble", "poster"):
        theme = LightTheme(look=cast(Any, look), styles={"td": {"color": "#012345"}})
        css = format_styles(from_components(Table, theme=theme))
        ends = css.rindex(block)
        alone = format_styles(from_components(Table, theme=LightTheme()))
        assert css.count(block) == alone.count(block) > 0
        assert ends < css.index("#012345")
        rules_of_look = [m.start() for m in re.finditer(r"^t[dhr]\b.*", css, re.M)]
        assert all(x < css.index(block) or x > ends for x in rules_of_look)
    old = format_styles(from_components(Table, theme=LightTheme(look="1.6")))
    assert block not in old and ".short-" not in old


@pytest.mark.parametrize(
    "value",
    ["2027-01-09", date(2027, 1, 9), "9 January 2027", "12:30", "3 of 20", "+1 200"],
)
def test_dates_have_no_line_break(value: Any) -> None:
    html = Table([{"A": "a long text", "B": x} for x in (value, None, "")]).to_html()
    assert '<table class="short-2">' in html
    css = format_styles(from_components(Table))
    [rule] = [x for x in css.splitlines() if ".short-2)" in x]
    assert "white-space: nowrap;" in rule
    found = [
        x.tag for x in parse_html(html).walk() if match(x, rule.partition(" { ")[0])
    ]
    assert found == ["td"] * 3


def test_other_texts_can_have_more_lines() -> None:
    for value in ("free", "3 rooms above the lake", "Room 7, in the garden"):
        assert "short" not in Table([{"A": value}, {"A": "12:30"}]).to_html()


def test_space_after_a_number() -> None:
    html = Table([{"A": "€64.50", "B": "out", "C": 1.5, "D": 2.5}]).to_html()
    css = format_styles(from_components(Table)).splitlines()
    [selector] = [
        x.partition(" { ")[0] for x in css if "number-1:not" in x and "-start" in x
    ]
    found = [x.text for x in parse_html(html).walk() if match(x, selector)]
    assert found == ["B", "out"]


def test_a_long_table_stays_a_table() -> None:
    """Nobody reads such a list, and browsers need six times as long for it."""
    head, row = TableHead(*HEADS), TableRow(*ROW)
    assert is_list(head, *[row] * 200)
    assert not is_list(head, *[row] * 201)
    assert is_list(head, *[row] * 201, becomes_list=True)
