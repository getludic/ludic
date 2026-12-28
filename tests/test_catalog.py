from typing import Annotated, Any

import pytest

from ludic.attrs import Attrs
from ludic.base import BaseElement
from ludic.catalog.forms import (
    ChoiceField,
    FieldMeta,
    Form,
    InputField,
    Option,
    SelectField,
    TextAreaField,
    create_fields,
)
from ludic.catalog.headers import H1, H2, H3, H4, Anchor
from ludic.catalog.items import Key, Pairs, Value
from ludic.catalog.lists import Item, List, NumberedList
from ludic.catalog.messages import (
    Message,
    MessageDanger,
    MessageInfo,
    MessageSuccess,
    MessageWarning,
    Title,
)
from ludic.catalog.navigation import Navigation, NavItem
from ludic.catalog.quotes import Quote
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.catalog.typography import Code, Link, Paragraph
from ludic.html import b, li, span, style
from ludic.styles import themes
from ludic.types import Safe
from ludic.utils import get_element_attrs_annotations


def test_link() -> None:
    link = Link("A link!", to="https://example.com")
    assert link.to_html() == '<a href="https://example.com" target="_blank">A link!</a>'
    link = Link("A link!", to="/home")
    assert link.to_html() == '<a href="/home">A link!</a>'


def test_paragraph() -> None:
    paragraph = Paragraph(
        "Hello, how ",
        b("are you"),
        "? Click ",
        Link("here", to="https://example.com"),
        ".",
    )
    assert isinstance(paragraph.children[3], Link)
    assert paragraph.children[3].attrs["to"] == "https://example.com"
    assert paragraph.to_string(pretty=False) == (
        "<Paragraph>"
          'Hello, how <b>are you</b>? Click <Link to="https://example.com">here</Link>.'
        "</Paragraph>"
    )  # fmt: skip
    assert paragraph.to_html() == (
        '<p>'
            'Hello, how <b>are you</b>? '
            'Click <a href="https://example.com" target="_blank">here</a>.'
        '</p>'
    )  # fmt: skip


def test_navigation() -> None:
    navigation = Navigation(
        NavItem("Home", to="/"),
        NavItem("About", to="/about"),
        id="nav",
    )
    assert navigation.to_html() == (
        '<nav id="nav" class="navigation">'
            '<ul class="stack small">'
                '<li class="nav-item"><a href="/" class="btn">Home</a></li>'
                '<li class="nav-item">'
                    '<a href="/about" class="btn">About</a>'
                '</li>'
            "</ul>"
        "</nav>"
    )  # fmt: skip


def test_pairs() -> None:
    pairs = Pairs(
        Key("Name"),
        Value("John"),
        Key("Age"),
        Value(42),
    )
    assert pairs.to_html() == (
        '<dl>'
            '<dt>Name</dt>'
            '<dd>John</dd>'
            '<dt>Age</dt>'
            '<dd>42</dd>'
        "</dl>"
    )  # fmt: skip


def test_tables() -> None:
    table = Table(
        TableHead("Name", "Age"),
        TableRow("John", 42),
        TableRow("Jane", 43),
    )

    assert table.header == ("Name", "Age")
    assert table.getlist("Name") == ["John", "Jane"]
    assert table.getlist("Age") == [42, 43]
    assert table.getlist("NOT_FOUND") == []

    assert len(table.children) > 2
    assert table.children[2].get_value(123) is None

    assert TableRow(b("John"), 42).get_value(0) == "John"

    assert table.to_html() == (
        '<div class="table">'
            "<table>"
                "<thead>"
                    '<tr><th>Name</th><th>Age</th></tr>'
                "</thead>"
                "<tbody>"
                    '<tr><td>John</td><td>42</td></tr>'
                    '<tr><td>Jane</td><td>43</td></tr>'
                "</tbody>"
            "</table>"
        "</div>"
    )  # fmt: skip


def test_form_fields() -> None:
    form = Form(
        InputField(value="Name", name="name"),
        TextAreaField("Description", name="description"),
    )

    assert form.to_html() == (
        '<form class="form stack">'
            '<div class="form-field">'
                '<input value="Name" name="name" id="name">'
            "</div>"
            '<div class="form-field">'
                '<textarea name="description" id="description">Description</textarea>'
            "</div>"
        "</form>"
    )  # fmt: skip

    form = Form(
        InputField(value="Name", name="name", label="Foo"),
        TextAreaField("Description", name="description", label="Bar"),
    )

    assert form.to_html() == (
        '<form class="form stack">'
            '<div class="form-field">'
                '<label for="name">Foo</label>'
                '<input value="Name" name="name" id="name">'
            "</div>"
            '<div class="form-field">'
                '<label for="description">Bar</label>'
                '<textarea name="description" id="description">Description</textarea>'
            "</div>"
        "</form>"
    )  # fmt: skip


def test_header_anchor() -> None:
    assert Anchor(target="test").to_html() == '<a href="#test" class="anchor">#</a>'
    assert (
        Anchor("url", target="test").to_html()
        == '<a href="#test" class="anchor">url</a>'
    )


def test_headers() -> None:
    assert H1("Header 1").to_html() == "<h1>Header 1</h1>"
    assert H2("Header 2").to_html() == "<h2>Header 2</h2>"
    assert H3("Header 3").to_html() == "<h3>Header 3</h3>"
    assert H4("Header 4").to_html() == "<h4>Header 4</h4>"

    theme = themes.LightTheme(
        headers=themes.Headers(
            h1=themes.Header(anchor=True),
            h2=themes.Header(anchor=True),
            h3=themes.Header(anchor=True),
            h4=themes.Header(anchor=True),
        )
    )
    assert theme.use(H1("Header 1")).to_html() == (
        '<div class="with-anchor">'
            '<h1 id="header-1">Header 1</h1>'
            '<a href="#header-1" class="anchor">#</a>'
        '</div>'
    )  # fmt: skip
    assert theme.use(H2("Header 2")).to_html() == (
        '<div class="with-anchor">'
            '<h2 id="header-2">Header 2</h2>'
            '<a href="#header-2" class="anchor">#</a>'
        '</div>'
    )  # fmt: skip
    assert theme.use(H3("Header 3")).to_html() == (
        '<div class="with-anchor">'
            '<h3 id="header-3">Header 3</h3>'
            '<a href="#header-3" class="anchor">#</a>'
        '</div>'
    )  # fmt: skip
    assert theme.use(H4("Header 4")).to_html() == (
        '<div class="with-anchor">'
            '<h4 id="header-4">Header 4</h4>'
            '<a href="#header-4" class="anchor">#</a>'
        '</div>'
    )  # fmt: skip


def test_messages() -> None:
    assert Message("test").to_html() == (
        '<div class="message"><div class="content">test</div></div>'
    )
    assert Message(Title("Title"), "Content message").to_html() == (
        '<div class="message">'
        '<div class="title">Title</div>'
        '<div class="content">Content message</div>'
        "</div>"
    )
    assert MessageSuccess("test").to_html() == (
        '<div class="message success"><div class="content">test</div></div>'
    )
    assert MessageInfo("test").to_html() == (
        '<div class="message info"><div class="content">test</div></div>'
    )
    assert MessageWarning("test").to_html() == (
        '<div class="message warning"><div class="content">test</div></div>'
    )
    assert MessageDanger("test").to_html() == (
        '<div class="message danger"><div class="content">test</div></div>'
    )


def test_choice_field() -> None:
    assert ChoiceField(
        choices=[("yes", "Yes"), ("no", "No")],
        selected="yes",
        name="yes_no",
        label="Test",
    ).to_html() == (
        '<div class="form-field">'
            '<p class="form-label">Test</p>'
            '<div class="choice-field">'
                '<input '
                    'id="yes" value="yes" checked="checked" name="yes_no" type="radio"'
                '>'
                '<label for="yes">Yes</label>'
            '</div>'
            '<div class="choice-field">'
                '<input id="no" value="no" name="yes_no" type="radio">'
                '<label for="no">No</label>'
            '</div>'
        '</div>'
    )  # fmt: skip


def test_choice_field_id() -> None:
    assert ChoiceField(
        choices=[("yes", "Yes"), ("no", "No")], name="agree", id="new-agree"
    ).to_html() == (
        '<div id="new-agree" class="form-field">'
            '<div class="choice-field">'
                '<input id="new-agree-yes" value="yes" name="agree" type="radio">'
                '<label for="new-agree-yes">Yes</label>'
            '</div>'
            '<div class="choice-field">'
                '<input id="new-agree-no" value="no" name="agree" type="radio">'
                '<label for="new-agree-no">No</label>'
            '</div>'
        '</div>'
    )  # fmt: skip


def test_field_id() -> None:
    assert InputField(name="email", id="new-email", label="Email").to_html() == (
        '<div class="form-field">'
        '<label for="new-email">Email</label><input name="email" id="new-email">'
        "</div>"
    )
    assert SelectField(
        Option("One", value="1"), name="number", id="new-number", label="Number"
    ).to_html() == (
        '<div class="form-field">'
        '<label for="new-number">Number</label>'
        '<select name="number" id="new-number"><option value="1">One</option></select>'
        "</div>"
    )
    assert TextAreaField("x", name="note", id="new-note", label="Note").to_html() == (
        '<div class="form-field">'
        '<label for="new-note">Note</label>'
        '<textarea name="note" id="new-note">x</textarea>'
        "</div>"
    )
    # An empty id is the same as none
    assert 'id="email"' in InputField(name="email", id="").to_html()
    assert 'id="email"' in InputField(id="email").to_html()


def test_created_field_id() -> None:
    class CustomerAttrs(Attrs):
        name: Annotated[str, FieldMeta(attrs={"id": "new-name"})]
        email: Annotated[str, FieldMeta()]

    name, email = create_fields({"name": "Joe", "email": "j@x.cz"}, spec=CustomerAttrs)
    assert '<label for="new-name">' in name.to_html()
    assert 'id="new-name" name="name"' in name.to_html()
    assert 'name="email" id="email"' in email.to_html()


def test_select_field_meta_can_be_used_repeatedly() -> None:
    meta = FieldMeta(
        kind="select", attrs={"options": [{"value": "cz", "label": "Czechia"}]}
    )
    for key in ("country:id:1", "country:id:2"):
        assert ">Czechia</option>" in meta.format(key, "cz").to_html()


@pytest.mark.parametrize(
    ("cls", "attrs"),
    [
        (InputField, {}),
        (SelectField, {}),
        (TextAreaField, {}),
        (ChoiceField, {"choices": [("yes", "Yes")]}),
        (Title, {}),
    ],
)
def test_accepted_attributes_are_rendered(
    cls: type[BaseElement], attrs: dict[str, Any]
) -> None:
    # The choices set these, passing them raises an error
    ignored = {"choices", "selected", "checked", "value"} if attrs else set()
    for name in get_element_attrs_annotations(cls).keys() - ignored:
        value: Any = "sentinel"
        if name == "classes":
            value = ["sentinel"]
        elif name in ("style", "dataset", "attrs"):
            value = {"x": "sentinel"}
        assert "sentinel" in cls(**attrs, **{name: value}).to_html(), name


def test_items() -> None:
    assert List("A", "B", "C").to_html() == "<ul><li>A</li><li>B</li><li>C</li></ul>"
    assert List(f"Test {b("yes")}", "D").to_html() == (
        "<ul>"
          "<li>Test <b>yes</b></li>"
          "<li>D</li>"
        "</ul>"
    )  # fmt: skip
    assert NumberedList(
        Item(f"Test {b("ol")}"),
        Item("E"),
    ).to_html() == (
        "<ol>"
          "<li>Test <b>ol</b></li>"
          "<li>E</li>"
        "</ol>"
    )  # fmt: skip


def test_quote_paragraphs() -> None:
    assert Quote("First.\n\nSecond.").to_html() == (
        '<div class="quote">'
          "<blockquote><p>First.</p><p>Second.</p></blockquote>"
        "</div>"
    )  # fmt: skip
    assert Quote(f"One {Code('a')}.\n\nTwo {Code('b')}.").to_html() == (
        '<div class="quote">'
          "<blockquote>"
            '<p>One <code class="code">a</code>.</p>'
            '<p>Two <code class="code">b</code>.</p>'
          "</blockquote>"
        "</div>"
    )  # fmt: skip
    assert Quote(f"{Code('a')}\n\n{Code('b')}").to_html() == (
        '<div class="quote">'
          "<blockquote>"
            '<p><code class="code">a</code></p>'
            '<p><code class="code">b</code></p>'
          "</blockquote>"
        "</div>"
    )  # fmt: skip
    assert Quote(Safe("<i>a</i>\n\n<i>b</i>")).to_html() == (
        '<div class="quote">'
          "<blockquote><p><i>a</i></p><p><i>b</i></p></blockquote>"
        "</div>"
    )  # fmt: skip


def test_code_block_is_not_limited_by_the_measure() -> None:
    from ludic.catalog.typography import CodeBlock
    from ludic.html import style

    css = style.from_components(CodeBlock, theme=themes.LightTheme()).to_html()
    rules = {line.split(" {")[0]: line for line in css.splitlines() if " {" in line}
    assert "max-inline-size: none;" in rules[".code-block"]


def test_body_htmx_version() -> None:
    from ludic.catalog.pages import Body

    def src(version: str) -> str:
        return f'<body><script src="https://unpkg.com/htmx.org@{version}"></script>'

    # The default stays on htmx 2 when a new major version is released.
    assert Body(htmx_enabled=True).to_html().startswith(src("2"))

    assert Body(htmx_version="2.0.4").to_html().startswith(src("2.0.4"))
    assert Body(htmx_version="latest").to_html().startswith(src("latest"))
    assert Body(htmx_path="/htmx.js").to_html() == (
        '<body><script src="/htmx.js"></script></body>'
    )
    assert Body().to_html() == "<body></body>"


def test_textarea_field_from_metadata_keeps_the_value() -> None:
    from ludic.catalog.forms import FieldMeta

    meta = FieldMeta(kind="textarea", label=None)
    assert meta.format("bio", "Hi <b>").to_html() == (
        '<div class="form-field">'
        '<textarea name="bio" id="bio">Hi &lt;b&gt;</textarea></div>'
    )
    assert meta.format("bio", None).to_html() == (
        '<div class="form-field"><textarea name="bio" id="bio"></textarea></div>'
    )


def test_html_page_attributes() -> None:
    from ludic.catalog.pages import Body, Head, HtmlPage

    page = HtmlPage(Head(load_styles=False), Body("Hi")).to_html()
    assert page.startswith("<!doctype html>\n<html><head>")

    page_cs = HtmlPage(Head(load_styles=False), Body("Hi"), lang="cs", dir="ltr")
    assert page_cs.to_html() == page.replace("<html>", '<html lang="cs" dir="ltr">')


def test_option_with_elements() -> None:
    assert SelectField(
        Option(span("Czechia"), " (CZ)", value="cz"),
        Option(b("Slovakia"), " & co", value="sk"),
        name="country",
    ).to_html() == (
        '<div class="form-field"><select name="country" id="country">'
        '<option value="cz"><span>Czechia</span> (CZ)</option>'
        '<option value="sk"><b>Slovakia</b> &amp; co</option>'
        "</select></div>"
    )


def test_nav_item_does_not_change_the_list_of_classes() -> None:
    classes = ["item"]
    active = NavItem("Home", to="/", active=True, classes=classes)
    for _ in range(2):
        assert active.to_html() == (
            '<li class="item active nav-item"><a href="/" class="btn">Home</a></li>'
        )
    assert NavItem("About", to="/about", classes=classes).to_html() == (
        '<li class="item nav-item"><a href="/about" class="btn">About</a></li>'
    )
    assert classes == ["item"]


def test_nav_item_with_active_subsection_does_not_change_the_list_of_classes() -> None:
    classes = ["item"]
    item = NavItem("Home", to="/", active_subsection=True, classes=classes)
    for _ in range(2):
        assert item.to_html() == (
            '<li class="item active-subsection nav-item">'
            '<a href="/" class="btn">Home</a></li>'
        )
    assert classes == ["item"]


def test_lists_keep_li() -> None:
    items = ("A", li("B", id="b"), Item("C"))
    html = '<li>A</li><li id="b">B</li><li>C</li>'
    assert List(*items).to_html() == f"<ul>{html}</ul>"
    assert NumberedList(*items).to_html() == f"<ol>{html}</ol>"


def test_form_fields_are_as_wide_as_buttons() -> None:
    """The limit of an input would be narrower, because its text is smaller."""
    css = style.from_components(InputField, theme=themes.LightTheme()).to_html()
    assert ".form-field { max-inline-size: 70ch; }" in css
    assert "inline-size: 100%; max-inline-size: none;" in css
