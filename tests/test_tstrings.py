"""Conversions, format specs and nesting of t-strings."""

import datetime
from collections.abc import Callable
from typing import Any

import pytest

from ludic import Blank
from ludic.attrs import GlobalAttrs
from ludic.base import BaseElement
from ludic.catalog.buttons import Button, ButtonLink
from ludic.catalog.forms import ChoiceField
from ludic.catalog.headers import H2, Anchor
from ludic.catalog.lists import Item, List, NumberedList
from ludic.catalog.navigation import NavHeader, NavItem, TableOfContents
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.catalog.tabs import Tab, Tabs
from ludic.catalog.typography import CodeBlock, Link, Paragraph
from ludic.components import Component
from ludic.format import process_template
from ludic.html import a, b, div, i, p, span, style, td, textarea, title
from ludic.styles.collect import format_styles
from ludic.types import AnyChildren, Safe

PAYLOAD = "<script>alert(1)</script>"
ESCAPED = "&lt;script&gt;alert(1)&lt;/script&gt;"


class Hostile:
    """Every way to turn it into text returns markup marked as safe."""

    def __format__(self, spec: str) -> str:
        return Safe(PAYLOAD)

    def __str__(self) -> str:
        return Safe(PAYLOAD)

    def __repr__(self) -> str:
        return Safe(PAYLOAD)


class HostileStr(str):
    """A string whose own ``__str__`` and ``__format__`` cannot be trusted."""

    escape = False

    def __format__(self, spec: str) -> str:
        return self

    def __str__(self) -> str:
        return self

    def __repr__(self) -> str:
        return self


class FormattedElement(Component[AnyChildren, GlobalAttrs]):
    def __format__(self, spec: str) -> str:
        return Safe(self.to_html())

    def render(self) -> b:
        return b(*self.children)


def test_format_specs() -> None:
    width = 8
    assert p(t"{1.5:.2f}").to_html() == "<p>1.50</p>"
    assert p(t"{1234567:,} {7:03d} {0.25:.0%}").to_html() == "<p>1,234,567 007 25%</p>"
    assert p(t"[{'ab':>{width}}]").to_html() == "<p>[      ab]</p>"
    assert p(t"{datetime.date(2026, 1, 2):%d/%m/%Y}").to_html() == "<p>02/01/2026</p>"
    # An empty spec is the same as none.
    assert p(t"{b('x'):}").to_html() == "<p><b>x</b></p>"


def test_conversions() -> None:
    name = "Zoë"
    assert p(t"{name!r}").to_html() == "<p>'Zoë'</p>"
    assert p(t"{name!s}").to_html() == "<p>Zoë</p>"
    assert p(t"{name!a}").to_html() == "<p>'Zo\\xeb'</p>"
    assert p(t"{name=}").to_html() == "<p>name='Zoë'</p>"
    # The conversion is applied first.
    assert p(t"{name!r:>7}|{1.5!s:>5}").to_html() == "<p>  'Zoë'|  1.5</p>"


def test_invalid_format_spec_raises() -> None:
    text: Any = "x"
    with pytest.raises(ValueError):
        p(t"{text:.2f}")
    with pytest.raises(TypeError):
        p(t"{None:.2f}")


def test_values_without_spec_are_unchanged() -> None:
    values = ("text", 1, 1.5, True, None, Safe("<i>"), b("x"), Blank("y"), [1], Hostile)
    text, one, half, true, none, safe, bold, blank, items, cls = values
    template = t"{text}{one}{half}{true}{none}{safe}{bold}{blank}{items}{cls}"
    parts = process_template(template)
    assert len(parts) == len(values)
    assert all(part is value for part, value in zip(parts, values, strict=True))


@pytest.mark.parametrize(
    "value",
    [PAYLOAD, Safe(PAYLOAD), Hostile(), HostileStr(PAYLOAD)],
    ids=["str", "Safe", "Hostile", "HostileStr"],
)
def test_formatted_values_are_escaped(value: Any) -> None:
    templates = [
        t"{value!s}",
        t"{value!r}",
        t"{value!a}",
        t"{value:s}",
        t"{value!s:s}",
        t"{value!r:s}",
        t"{t'{t"{value:s}"}'}",
    ]
    for template in templates:
        (part,) = process_template(template)
        assert type(part) is str
        for dom in (p(template), Blank(template), Paragraph(template), List(template)):
            assert "<script" not in dom.to_html()
            assert ESCAPED in dom.to_html()
        assert ESCAPED in a("x", title=template).to_html()


def test_formatted_elements_are_text() -> None:
    assert p(t"{b('x')!s}").to_html() == "<p>&lt;b&gt;x&lt;/b&gt;</p>"
    assert p(t"{b('x')!r}").to_html() == "<p>&lt;b&gt;x&lt;/b&gt;</p>"
    assert p(t"{b('x')!s:.2}").to_html() == "<p>&lt;b</p>"

    with pytest.raises(TypeError, match="unsupported format string"):
        p(t"{b('x'):>10}")

    formatted = FormattedElement(PAYLOAD)
    assert p(t"{formatted:x}").to_html() == (
        "<p>&lt;b&gt;&amp;lt;script&amp;gt;alert(1)&amp;lt;/script&amp;gt;&lt;/b&gt;</p>"
    )


def test_nested_tstrings() -> None:
    level1 = t"1 {b('b')} {PAYLOAD} {1.5:.2f}"
    level2 = t"2 {level1} {i(level1)}"
    level3 = t"3 {level2} {Safe('<hr>')}{t''}"
    inner = f"1 <b>b</b> {ESCAPED} 1.50"
    dom = p(level3)
    assert dom.to_html() == f"<p>3 2 {inner} <i>{inner}</i> <hr></p>"
    assert dom.text == f"3 2 1 b {PAYLOAD} 1.50 1 b {PAYLOAD} 1.50 <hr>"
    assert "Template(" not in dom.to_string()
    assert dom == p(*process_template(level3))
    assert p(t"{t'{t"{t''}"}'}").children == ()


def test_many_nested_tstrings() -> None:
    template = t"{PAYLOAD}"
    for _ in range(50):
        template = t"({template})"
    assert p(template).to_html() == f"<p>{'(' * 50}{ESCAPED}{')' * 50}</p>"


def test_formatted_nested_tstrings() -> None:
    nested = t"{Safe(PAYLOAD)}"
    with pytest.raises(TypeError, match="unsupported format string"):
        p(t"{nested:>10}")
    with pytest.raises(TypeError, match="remove the conversion"):
        p(t"{nested!s}")
    # The representation is useful for debugging, but it is still only text.
    html = p(t"{nested=}").to_html()
    assert html.startswith("<p>nested=Template(")
    assert ESCAPED in html
    assert "<script" not in html


def test_lists_of_tstrings() -> None:
    items = [t"{n:02d} {b(n)} {PAYLOAD}" for n in (1, 2)]
    assert div(*items).to_html() == (
        f"<div>01 <b>1</b> {ESCAPED}02 <b>2</b> {ESCAPED}</div>"
    )
    # A list as one child is not supported, it stays its escaped Python text.
    assert "<script" not in div(t"{items}").to_html()


def test_wrap_in() -> None:
    nested = t"{1:02d} {b('x')}"
    for cls in (List, NumberedList):
        dom = cls(t"a {t'b {nested}'}", t"{PAYLOAD!s}")
        assert dom.children == (Item("a ", "b ", "01", " ", b("x")), Item(PAYLOAD))
        assert f"<li>a b 01 <b>x</b></li><li>{ESCAPED}</li>" in dom.to_html()


def test_text_only_elements() -> None:
    for cls in (title, textarea):
        template: Any = t"{1.5:.2f} {t'{PAYLOAD}'}"
        name = cls.html_name
        assert cls(template).to_html() == f"<{name}>1.50 {ESCAPED}</{name}>"


def test_attributes() -> None:
    attrs: Any = {
        "href": t"/users/{7:03d}?a=1&b={t'{"x"!r}'}",
        "class_": t"c-{1}",
        "classes": [t"d-{2:02d}"],
        "style": {"width": t"{12.345:.1f}%"},
        "data_x": t'{Safe("<&")}{Safe("<&")!s}"{PAYLOAD}{b("x")}',
        "hidden": t"",
    }
    assert a("x", **attrs).to_html() == (
        '<a href="/users/007?a=1&amp;b=\'x\'" class="c-1 d-02" '
        'style="width:12.3%" '
        f'data-x="<&&lt;&amp;&quot;{ESCAPED}&lt;b&gt;x&lt;/b&gt;">x</a>'
    )
    assert a("x", **attrs).aliased_attrs["href"] == "/users/007?a=1&b='x'"


def test_attributes_like_in_f_strings() -> None:
    value = '"a" <b> & c'
    dom = a("x", href=t"/{value}", title=t"{value!r}{1.5:.2f}{None}{t'{value}'}")
    assert dom.to_html() == (
        '<a href="/&quot;a&quot; &lt;b&gt; &amp; c" '
        "title=\"'&quot;a&quot; &lt;b&gt; &amp; c'1.50None"
        '&quot;a&quot; &lt;b&gt; &amp; c">x</a>'
    )


def test_attributes_are_compared_by_text() -> None:
    assert div(id=t"row-{1}") == div(id=t"row-{1}")
    assert div(id=t"row-{1}") == div(id="row-1")
    assert div(id=t"row-{1}") != div(id=t"row-{2}")
    assert div(id=t"row-{1}") != div(id=t"row-{1}", title="x")


def test_style_element() -> None:
    css = t"a > b {{ width: {1.5:.2f}px; {t'color: {"red"}'} }}"
    assert style(css).to_html() == (
        "<style>\na > b { width: 1.50px; color: red }\n</style>"
    )
    slash = "/style>" + PAYLOAD
    for template in (t"{'</style>' + PAYLOAD}", t"<{slash}", t"{Safe('</style>')}"):
        html = style(template).to_html()
        assert html.count("</") == 1
        assert html.endswith("\n</style>")

    styles: Any = {"a": {"width": t"{1.5:.2f}px", "content": t"'{'</style>'}'"}}
    assert (
        format_styles(styles) == "a { width: 1.50px; content: '\\3c \\2f style\\3e '; }"
    )


@pytest.mark.parametrize(
    ("create", "expected"),
    [
        (lambda t: Link(t, to="/"), '<a href="/">{}</a>'),
        (lambda t: ButtonLink(t, to="/"), '<a href="/" class="btn">{}</a>'),
        (lambda t: Button(t), '<button class="btn">{}</button>'),
        (lambda t: NavHeader(t), '<h2 class="nav-header">{}</h2>'),
        (lambda t: Anchor(t, target="x"), '<a href="#x" class="anchor">{}</a>'),
        (
            lambda t: NavItem(t, to="/"),
            '<li class="nav-item"><a href="/" class="btn small">{}</a></li>',
        ),
    ],
)
def test_catalog_renders_all_parts(
    create: Callable[[Any], BaseElement], expected: str
) -> None:
    html = create(t"No. {7:03d} {t'<{b("x")}>'}").to_html()
    assert html.replace(" small", "") == expected.replace(" small", "").format(
        "No. 007 &lt;<b>x</b>&gt;"
    )


def test_catalog_attributes() -> None:
    value: Any = t"x-{7:03d}"
    url: Any = t"https://example.com/{1}"
    assert Link("x", to=url).to_html() == (
        '<a href="https://example.com/1" target="_blank">x</a>'
    )
    assert 'id="x-007"' in H2("x", id=value, anchor=True).to_html()
    assert 'href="#x-007"' in H2("x", id=value, anchor=True).to_html()
    assert 'href="#x-007"' in TableOfContents(H2("x", id=value)).to_html()
    choices = ChoiceField(name="n", id=value, choices=[("a", "A")]).to_html()
    assert 'id="x-007-a"' in choices
    assert 'for="x-007-a"' in choices
    tabs = Tabs(Tab("x", label=value), name=value).to_html()
    assert 'id="x-007-0"' in tabs
    assert ">x-007</label>" in tabs
    assert Tabs(Tab("x", label=value)).to_html() == (
        Tabs(Tab("x", label="x-007")).to_html()
    )


def test_tstring_in_a_row_is_one_cell() -> None:
    """Otherwise all columns after it would move."""
    row = TableRow("Ann", t"Thursday, {b('today')}", t"{42}", t"")
    assert row.to_html() == (
        "<tr><td>Ann</td><td>Thursday, <b>today</b></td><td>42</td><td></td></tr>"
    )
    assert [row.get_value(index) for index in range(3)] == [
        *("Ann", "Thursday, today", 42)
    ]
    head = TableHead(t"Total in {b('EUR')}", [t"a {1}", "b"])
    assert head.to_html() == (
        "<tr><th>Total in <b>EUR</b></th><th>a 1</th><th>b</th></tr>"
    )
    assert head.header == ("Total in EUR", "a 1", "b")
    # Somebody can write the cells in it
    row = TableRow(t"{td('Ann')}{td(42, class_='x')}")
    assert row.to_html() == '<tr><td>Ann</td><td class="x">42</td></tr>'


def test_catalog_values() -> None:
    table = Table(
        TableHead(t"{1:02d}", span(t"{t'n'}")), TableRow(t"{1.5:.2f}", span(t"{t'v'}"))
    )
    assert table.header == ("01", "n")
    assert table.getlist("01") == ["1.50"]
    assert table.getlist("n") == ["v"]
    code: Any = t"x = {t'{PAYLOAD!r}'}"
    assert CodeBlock(code).to_html().count("<script") == 0
    assert "x = '" in CodeBlock(code).to_html()
