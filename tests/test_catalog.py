import re
from typing import Annotated, Any

import pytest

from ludic.attrs import Attrs
from ludic.base import BaseElement
from ludic.catalog.buttons import ButtonLink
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
from ludic.catalog.headers import H1, H2, H3, H4, Anchor, WithAnchor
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
from ludic.catalog.pages import Body
from ludic.catalog.quotes import Quote
from ludic.catalog.tables import ColumnMeta, Table, TableHead, TableRow, create_rows
from ludic.catalog.typography import Code, Link, Paragraph
from ludic.components import Blank
from ludic.html import b, h2, li, meta, span, style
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


def test_pairs_without_a_value() -> None:
    items = {"first_name": "John", "age": None, "email": ""}.items()
    assert Pairs(items=items).to_html() == (
        "<dl><dt>First Name</dt><dd>John</dd><dt>Age</dt><dd></dd>"
        "<dt>Email</dt><dd></dd></dl>"
    )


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


def test_headers_with_t_strings() -> None:
    assert H1(t"The {Code('style')} Attribute").to_html() == (
        '<h1>The <code class="code">style</code> Attribute</h1>'
    )
    assert H4(t"{Code('ludic.types')}").to_html() == (
        '<h4><code class="code">ludic.types</code></h4>'
    )

    theme = themes.LightTheme(headers=themes.Headers(h3=themes.Header(anchor=True)))
    assert theme.use(H3(t"The {Code('style')} Attribute")).to_html() == (
        '<div class="with-anchor">'
            '<h3 id="the-style-attribute">'
                'The <code class="code">style</code> Attribute'
            '</h3>'
            '<a href="#the-style-attribute" class="anchor">#</a>'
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
        '<div role="radiogroup" aria-labelledby="yes_no-label" class="form-field">'
            '<p id="yes_no-label" class="form-label">Test</p>'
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


def test_choice_field_label_id() -> None:
    html = ChoiceField(choices=[("a", "A")], name="x", id="y", label="L").to_html()
    assert html.startswith(
        '<div id="y" role="radiogroup" aria-labelledby="y-label" class="form-field">'
        '<p id="y-label" class="form-label">L</p>'
    )
    # Without a name, there is nothing to make the id from
    html = ChoiceField(choices=[("a", "A")], label="L").to_html()
    assert html.startswith('<div class="form-field"><p class="form-label">L</p>')


def test_field_without_label_has_a_name() -> None:
    def render(meta: FieldMeta, key: str = "is_active:id:1") -> str:
        return meta.format(key, "").to_html()

    kinds: list[Any] = ["input", "textarea", "checkbox", "select"]
    for kind in kinds:
        assert 'aria-label="Is Active"' in render(FieldMeta(kind=kind, label=None))
        assert "aria-label" not in render(FieldMeta(kind=kind))
    assert "aria-label" not in render(FieldMeta(type="hidden", label=None))

    own: list[Any] = [
        {"aria_label": "Own"},
        {"aria_labelledby": "heading"},
        {"title": "Own"},
        {"aria_hidden": "true"},
    ]
    for attrs in own:
        html = render(FieldMeta(label=None, attrs=attrs))
        assert "Is Active" not in html
        assert attrs.popitem()[1] in html


def test_field_in_a_row_is_called_like_its_column() -> None:
    checkbox = FieldMeta(kind="checkbox", label=None)
    own = FieldMeta(kind="checkbox", label=None, attrs={"aria_label": "Own"})

    class RowAttrs(Attrs):
        is_active: Annotated[bool, ColumnMeta(kind=checkbox)]
        admin: Annotated[bool, ColumnMeta(kind=checkbox, label="Administrator")]
        other: Annotated[bool, ColumnMeta(kind=own, label="Other")]

    row = RowAttrs(is_active=True, admin=True, other=True)
    html = Table(*create_rows([row], spec=RowAttrs)).to_html()
    assert re.findall("<th>(.*?)</th>", html) == ["Is Active", "Administrator", "Other"]
    names = re.findall('aria-label="(.*?)"', html)
    assert names == ["Is Active", "Administrator", "Own"]
    assert checkbox.attrs is None


def test_label_of_a_field_in_a_row() -> None:
    plain = FieldMeta()

    class RowAttrs(Attrs):
        id: Annotated[int, ColumnMeta(identifier=True)]
        email: Annotated[str, ColumnMeta(kind=plain)]
        phone: Annotated[str, ColumnMeta(kind=FieldMeta(), label="Mobile")]
        note: Annotated[str, ColumnMeta(kind=FieldMeta(label="Own"))]

    people = {"a": RowAttrs(id=1, email="x", phone="y", note="z")}
    head, *rows = create_rows(people.values(), spec=RowAttrs)
    assert head.children == ("Id", "Email", "Mobile", "Note")

    (row,) = rows
    html = row.to_html()
    assert re.findall("<label.*?>(.*?)</label>", html) == ["Own"]
    assert re.findall('aria-label="(.*?)"', html) == ["Email", "Mobile"]
    assert plain == FieldMeta()

    # A form has no headers, so there the label is visible.
    assert ">Email</label>" in plain.format("email", "x").to_html()


@pytest.mark.parametrize(
    ("attrs", "message"),
    [
        (
            {"value": "r"},
            "ChoiceField got value='r', but each choice has its own. "
            "Use selected='r' for the one that is chosen.",
        ),
        (
            {"checked": True},
            "ChoiceField got checked=True, but each choice has its own. "
            "Use selected='...' for the one that is chosen.",
        ),
    ],
)
def test_choice_field_has_no_value(attrs: Any, message: str) -> None:
    field = ChoiceField(name="color", choices=[("r", "Red")], **attrs)
    with pytest.raises(TypeError, match=f"^{re.escape(message)}"):
        field.to_html()


def test_active_item_is_the_current_page() -> None:
    assert 'aria-current="page"' in NavItem("Home", to="/", active=True).to_html()
    assert "aria-current" not in NavItem("Home", to="/").to_html()
    section = NavItem("Home", to="/", active_subsection=True)
    assert "aria-current" not in section.to_html()
    assert 'aria-current="step"' in Link("x", to="/", aria_current="step").to_html()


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
    for cls, tag in ((List, "ul"), (NumberedList, "ol")):
        items = cls("A", li("B", id="b"), Item("C"), [li("D")], map(li, "E"))
        assert items.to_html() == (
            f'<{tag}><li>A</li><li id="b">B</li><li>C</li><li>D</li><li>E</li></{tag}>'
        )
    assert List("A", "B", "C").to_html() == "<ul><li>A</li><li>B</li><li>C</li></ul>"
    assert List(t"Test {b("yes")}", "D").to_html() == (
        "<ul>"
          "<li>Test <b>yes</b></li>"
          "<li>D</li>"
        "</ul>"
    )  # fmt: skip
    assert NumberedList(
        Item(t"Test {b("ol")}"),
        Item("E"),
    ).to_html() == (
        "<ol>"
          "<li>Test <b>ol</b></li>"
          "<li>E</li>"
        "</ol>"
    )  # fmt: skip


def test_quote_with_tstring() -> None:
    quote = Quote(
        t"One {Code('select')} depends on another.",
        source_url="https://htmx.org/examples/value-select/",
    )
    assert quote.to_html() == (
        '<div class="quote">'
          "<blockquote>"
            '<p>One <code class="code">select</code> depends on another.</p>'
          "</blockquote>"
          "<footer>"
            "Source: "
            '<a href="https://htmx.org/examples/value-select/">'
              "https://htmx.org/examples/value-select/"
            "</a>"
          "</footer>"
        "</div>"
    )  # fmt: skip


def test_quote_paragraphs() -> None:
    assert Quote("First.\n\nSecond.").to_html() == (
        '<div class="quote">'
          "<blockquote><p>First.</p><p>Second.</p></blockquote>"
        "</div>"
    )  # fmt: skip
    assert Quote(t"One {Code('a')}.\n\nTwo {Code('b')}.").to_html() == (
        '<div class="quote">'
          "<blockquote>"
            '<p>One <code class="code">a</code>.</p>'
            '<p>Two <code class="code">b</code>.</p>'
          "</blockquote>"
        "</div>"
    )  # fmt: skip
    assert Quote(t"{Code('a')}\n\n{Code('b')}").to_html() == (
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


def test_head_with_dark_theme() -> None:
    from ludic.catalog.pages import DARK_STYLES_ID, Head

    head = Head(
        title="Dark",
        theme=themes.LightTheme(),
        dark_theme=themes.DarkTheme(),
    ).to_html()

    assert head.count("<style") == 2
    assert '<style type="text/css">' in head
    assert (
        f'<style media="(prefers-color-scheme: dark)" id="{DARK_STYLES_ID}" '
        'type="text/css">'
    ) in head
    assert "html { color-scheme: light; " in head
    assert "html { color-scheme: dark; " in head
    assert 'localStorage.getItem("ludic-color-scheme")' in head
    # The script restoring the scheme must run after the dark styles exist.
    assert head.index("localStorage") > head.index(DARK_STYLES_ID)


def test_head_without_dark_theme() -> None:
    from ludic.catalog.pages import Head

    head = Head(title="Light").to_html()
    assert head.count("<style") == 1
    assert "localStorage" not in head


def test_head_htmx_config() -> None:
    from ludic.catalog.pages import Head

    assert (
        '<meta name="htmx-config" content="'
        "{&quot;defaultSwapStyle&quot;: &quot;outerHTML&quot;, "
        '&quot;defaultSwap&quot;: &quot;outerHTML&quot;}">'
    ) in Head().to_html()

    # A custom configuration replaces the default one.
    assert (
        '<meta name="htmx-config" content="'
        '{&quot;implicitInheritance&quot;: true, &quot;noSwap&quot;: [204]}">'
    ) in Head(htmx_config={"implicitInheritance": True, "noSwap": [204]}).to_html()
    assert "htmx-config" not in Head(htmx_config={}).to_html()


def test_head_viewport() -> None:
    from ludic.catalog.pages import Head

    default = '<meta name="viewport" content="width=device-width, initial-scale=1">'
    charset = '<meta charset="utf-8">'
    assert f"{charset}{default}" in Head().to_html()
    assert '<meta name="viewport" content="width=500">' in (
        Head(viewport="width=500").to_html()
    )
    assert default in Head(charset=None).to_html()
    assert "viewport" not in Head(viewport=None).to_html()
    assert "viewport" not in Head(viewport="").to_html()

    # One among the children replaces it
    for child in (
        meta(name="viewport", content="width=500"),
        meta(name="ViewPort", content="width=500"),
        Blank(meta(name="description"), meta(name="viewport", content="width=500")),
        Safe('<meta content="width=500" name="Viewport">'),
        Safe("<META NAME=viewport CONTENT='width=500'>"),
        t"{meta(name='viewport', content='width=500')}",
    ):
        html = Head(child).to_html()
        assert default not in html
        assert html.lower().count("viewport") == 1
    for other in (
        meta(name="description", content="viewport"),
        meta(charset="utf-8"),
        Safe('<meta name="description" content="viewport">'),
        "viewport",
    ):
        assert default in Head(other).to_html()


def test_body_htmx_version() -> None:
    from ludic.catalog.pages import Body

    def src(version: str) -> str:
        return f'<body><script src="https://unpkg.com/htmx.org@{version}"></script>'

    # The default stays on htmx 2 when a new major version is released.
    assert Body(htmx_enabled=True).to_html().startswith(src("2"))

    assert Body(htmx_version="2.0.4").to_html().startswith(src("2.0.4"))
    assert Body(htmx_version="4.0.2").to_html().startswith(src("4.0.2"))
    assert Body(htmx_version="latest").to_html().startswith(src("latest"))
    assert Body(htmx_path="/htmx.js").to_html() == (
        '<body><script src="/htmx.js"></script></body>'
    )
    assert Body().to_html() == "<body></body>"
    assert Body(htmx_enabled=False, htmx_version="2.0.4").to_html() == "<body></body>"


def test_color_scheme_toggle() -> None:
    from ludic.catalog.pages import ColorSchemeToggle

    toggle = ColorSchemeToggle().to_html()
    assert toggle.startswith('<button type="button" onclick="')
    assert 'aria-label="Switch between light and dark theme"' in toggle
    assert 'class="color-scheme-toggle"' in toggle
    assert '<span class="when-light"><svg' in toggle
    assert '<span class="when-dark"><svg' in toggle
    assert "&quot;ludic-dark-styles&quot;" in toggle

    custom = ColorSchemeToggle("Theme", aria_label="Theme").to_html()
    assert ">Theme</button>" in custom


def test_tabs() -> None:
    from ludic.catalog.tabs import Tab, Tabs

    tabs = Tabs(
        Tab("pip install ludic", label="pip"),
        Tab(b("uv add ludic"), label="uv"),
        id="install",
    )
    assert tabs.to_html() == (
        '<div id="install" class="tabs">'
            '<input type="radio" name="install" id="install-0" checked="checked" '
                'class="tab-input">'
            '<label for="install-0" class="tab-label">pip</label>'
            '<div class="tab-panel">pip install ludic</div>'
            '<input type="radio" name="install" id="install-1" class="tab-input">'
            '<label for="install-1" class="tab-label">uv</label>'
            '<div class="tab-panel"><b>uv add ludic</b></div>'
        "</div>"
    )  # fmt: skip


def test_tabs_default_name_is_stable() -> None:
    from ludic.catalog.tabs import Tab, Tabs

    first = Tabs(Tab("a", label="A"), Tab("b", label="B")).to_html()
    second = Tabs(Tab("a", label="A"), Tab("b", label="B")).to_html()
    other = Tabs(Tab("a", label="A"), Tab("c", label="C")).to_html()
    assert first == second
    assert 'name="tabs-' in first
    assert first.split('name="')[1][:14] != other.split('name="')[1][:14]


def test_code_block_with_copy_button() -> None:
    from ludic.catalog.typography import CodeBlock

    plain = CodeBlock("print(1)").to_html()
    assert plain == '<pre class="code-block">print(1)</pre>'

    block = CodeBlock("print(1)", copy_button=True, id="example").to_html()
    assert block.startswith('<div id="example" class="code-block"><pre>print(1)</pre>')
    assert '<button type="button" class="copy-button" aria-label="Copy code"' in block
    assert "navigator.clipboard.writeText" in block
    assert block.endswith(">Copy</button></div>")


def test_code_block_line_numbers_are_marked() -> None:
    from ludic.catalog.typography import CodeBlock

    block = CodeBlock("a = 1\nb = 2", language="python", line_numbers=True).to_html()
    assert block.count('class="line-number"') == 2


def test_code_block_with_label() -> None:
    from ludic.catalog.typography import CodeBlock

    assert CodeBlock("print(1)", label="app.py").to_html() == (
        '<div class="code-block">'
        '<div class="code-block-label">app.py</div>'
        "<pre>print(1)</pre>"
        "</div>"
    )


def test_table_of_contents() -> None:
    from ludic.catalog.headers import H1, H2, H3
    from ludic.catalog.navigation import TableOfContents
    from ludic.html import h2

    content = [
        H1("Guide"),
        H2("Getting Started", anchor=True),
        Paragraph("Text"),
        H3("Install It", anchor=True),
        h2("Usage", id="how-to-use"),
        H2("Example", anchor=False),
        h2("Plain"),
    ]
    assert TableOfContents(*content, label="On this page").to_html() == (
        '<nav aria-label="On this page" class="table-of-contents">'
            '<p class="toc-title">On this page</p>'
            "<ul>"
                '<li class="level-2">'
                    '<a href="#getting-started">Getting Started</a>'
                "</li>"
                '<li class="level-2"><a href="#how-to-use">Usage</a></li>'
            "</ul>"
        "</nav>"
    )  # fmt: skip
    deeper = TableOfContents(*content, max_level=3).to_html()
    assert '<li class="level-3"><a href="#install-it">Install It</a></li>' in deeper
    assert 'aria-label="Table of contents"' in deeper


def test_table_of_contents_links_match_header_anchors() -> None:
    from ludic.catalog.headers import H2
    from ludic.catalog.navigation import TableOfContents

    header = H2("Error Handlers", anchor=True)
    toc = TableOfContents(header).to_html()
    assert 'id="error-handlers"' in header.to_html()
    assert 'href="#error-handlers"' in toc

    # The default theme renders H2 without an anchor, so it has no id to link to.
    assert "<li" not in TableOfContents(H2("Error Handlers")).to_html()


def test_navbar() -> None:
    from ludic.catalog.navigation import NavBar

    assert NavBar(Link("App", to="/"), Link("Docs", to="/docs")).to_html() == (
        '<header class="navbar">'
            '<div class="navbar-content">'
                '<a href="/">App</a><a href="/docs">Docs</a>'
            "</div>"
        "</header>"
    )  # fmt: skip


def test_card() -> None:
    from ludic.catalog.cards import Card
    from ludic.html import h3

    assert Card(h3("Typed"), Paragraph("Checked by mypy.")).to_html() == (
        '<div class="card"><h3>Typed</h3><p>Checked by mypy.</p></div>'
    )
    assert Card(h3("Docs"), to="/docs", id="docs").to_html() == (
        '<a href="/docs" id="docs" class="card"><h3>Docs</h3></a>'
    )


def test_code_block_wrapper_styles() -> None:
    from ludic.catalog.typography import CodeBlock
    from ludic.html import style

    css = style.from_components(CodeBlock, theme=themes.LightTheme()).to_html()
    assert "div.code-block > pre { padding-block:" in css
    assert "color: inherit;" in css
    assert "div.code-block:has(> .copy-button) > pre {" in css


def test_code_block_is_not_limited_by_the_measure() -> None:
    from ludic.catalog.typography import CodeBlock
    from ludic.html import style

    css = style.from_components(CodeBlock, theme=themes.LightTheme()).to_html()
    rules = {line.split(" {")[0]: line for line in css.splitlines() if " {" in line}
    assert "max-inline-size: none;" in rules[".code-block"]
    assert "max-inline-size: none;" in rules["div.code-block > pre"]


def test_button_colors_from_theme() -> None:
    from ludic.catalog.buttons import Button
    from ludic.html import style
    from ludic.styles.types import Color

    def button_rules(theme: themes.Theme) -> dict[str, str]:
        css = style.from_components(Button, theme=theme).to_html()
        return {line.split(" {")[0]: line for line in css.splitlines() if " {" in line}

    default = button_rules(themes.LightTheme())
    assert "background-color: #f2f2f2;" in default[".btn"]
    assert "color: #222;" in default[".btn"]

    soft = button_rules(
        themes.LightTheme(
            name="soft",
            buttons=themes.Buttons(
                color=Color("#0b5f59"), background_color=Color("#ccfbf1")
            ),
        )
    )
    assert "background-color: #ccfbf1;" in soft[".btn"]
    assert "color: #0b5f59;" in soft[".btn"]
    assert "background-color: #ccfbf1;" in soft[":not(a).btn"]


def test_table_of_contents_with_heading_subclass() -> None:
    from ludic.catalog.navigation import TableOfContents

    class Heading(H2):
        pass

    toc = TableOfContents(Heading("Error Handlers", anchor=True)).to_html()
    assert 'href="#error-handlers"' in toc


def test_color_scheme_toggle_with_custom_on_click() -> None:
    from ludic.catalog.pages import ColorSchemeToggle

    assert 'onclick="toggle()"' in ColorSchemeToggle(on_click="toggle()").to_html()


def test_textarea_from_field_meta_keeps_value() -> None:
    meta = FieldMeta(kind="textarea", label=None)
    assert meta.format("bio", "Hello <b>").to_html() == (
        '<div class="form-field">'
        '<textarea name="bio" aria-label="Bio" id="bio">Hello &lt;b&gt;</textarea>'
        "</div>"
    )
    assert "None" not in meta.format("bio", None).to_html()


def test_html_page_attributes() -> None:
    from ludic.catalog.pages import Body, Head, HtmlPage

    page = HtmlPage(Head(load_styles=False), Body("Hi")).to_html()
    assert page.startswith("<!doctype html>\n<html><head>")

    page_cs = HtmlPage(Head(load_styles=False), Body("Hi"), lang="cs", dir="ltr")
    assert page_cs.to_html() == page.replace("<html>", '<html lang="cs" dir="ltr">')


def test_option_with_elements() -> None:
    assert SelectField(
        Option(span("Czechia"), " (CZ)", value="cz"),
        Option(t"{b('Slovakia')} & co", value="sk"),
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
            '<li class="item active nav-item">'
            '<a href="/" class="btn" aria-current="page">Home</a></li>'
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


def test_form_fields_are_as_wide_as_buttons() -> None:
    """The limit of an input would be narrower, because its text is smaller."""
    css = style.from_components(InputField, theme=themes.LightTheme()).to_html()
    assert ".form-field { max-inline-size: 70ch; }" in css
    (rule,) = re.findall(r"\.form-field select \{(.*?)\}", css)[:1]
    assert "max-inline-size: none;" in rule


def test_attributes_of_the_body() -> None:
    page = Body("x", hx_boost="true", class_="a", id="b", data_theme="dark")
    html = page.to_html()
    for text in ('hx-boost="true"', 'class="a"', 'id="b"', 'data-theme="dark"'):
        assert text in html.partition(">")[0]


def test_attributes_of_links() -> None:
    html = Link("x", to="/", class_="big", id="b").to_html()
    assert html == '<a href="/" class="big" id="b">x</a>'
    html = ButtonLink("x", to="/", class_="big", rel="next").to_html()
    assert 'rel="next"' in html
    assert re.search(r'class="[^"]*\bbig\b', html)
    assert re.search(r'class="[^"]*\bbtn\b', html)
    # An own target wins, but None is like a missing one
    address = "https://example.com"
    html = Link("x", to=address, target="_self").to_html()
    assert html == f'<a href="{address}" target="_self">x</a>'
    assert 'target="_blank"' in Link("x", to=address, target=None).to_html()


def test_attributes_of_with_anchor() -> None:
    header = h2("Two Words")
    html = WithAnchor(header, id="my", title="y").to_html()
    assert '<h2 id="my">' in html
    assert 'href="#my"' in html
    assert 'title="y"' in html.partition(">")[0]
    # The header can be used again, because it is not changed
    assert header.to_html() == "<h2>Two Words</h2>"
    assert '<h2 id="two-words">' in WithAnchor(header).to_html()
    # A header with an id keeps it
    html = WithAnchor(h2("x", id="own"), id="my").to_html()
    assert 'id="my"' in html.partition(">")[0]
    assert '<h2 id="own">' in html
    assert 'href="#own"' in html
