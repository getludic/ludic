import json
import pickle
import re
import string
from collections.abc import Callable
from html import unescape
from typing import Any, override

import pytest

from ludic import Blank, Component, NoAttrs
from ludic.base import BaseElement
from ludic.catalog.forms import InputField, Option, SelectField, TextAreaField
from ludic.catalog.typography import Link, Paragraph
from ludic.format import format_attr_value, format_attrs
from ludic.html import (
    a,
    area,
    b,
    button,
    div,
    i,
    iframe,
    img,
    input,
    option,
    p,
    strong,
    style,
    textarea,
)
from ludic.styles.themes import DarkTheme
from ludic.types import NoChildren, Safe


def test_format_attr_value() -> None:
    assert format_attr_value("foo", "bar") == "bar"
    assert format_attr_value("foo", "bar", is_html=True) == "bar"

    assert format_attr_value("foo", 1) == "1"
    assert format_attr_value("foo", 1, is_html=True) == "1"

    assert format_attr_value("foo", True) == "true"
    assert format_attr_value("foo", True, is_html=True) == "foo"

    assert format_attr_value("foo", False) == "false"
    assert format_attr_value("foo", False, is_html=True) == ""

    assert format_attr_value("hx-confirm", True) == "true"
    assert format_attr_value("hx-confirm", True, is_html=True) == "true"

    assert format_attr_value("hx-confirm", False) == "false"
    assert format_attr_value("hx-confirm", False, is_html=True) == ""
    assert format_attr_value("hx-boost", False, is_html=True) == "false"

    assert (
        format_attr_value("style", {"color": "red", "background": "blue"})
        == "color:red;background:blue"
    )


def test_template_processing() -> None:
    # With Python 3.14+, t-strings are processed into tuples of parts
    # Example: t"test {b("foo")} {i("bar")}" becomes ("test ", b("foo"), " ", i("bar"))
    assert div(t"test {b('foo')} {i('bar')}") == div("test ", b("foo"), " ", i("bar"))


def test_tstring_in_elements() -> None:
    # Simple t-string with elements
    text = t"test {b('baz')} {i('foo')}"
    assert div(text) == div("test ", b("baz"), " ", i("foo"))

    # Nested t-strings
    assert div(t"test {div(t'foo {b("nested")}, {i("nested2")}')}") == div(
        "test ",
        div("foo ", b("nested"), ", ", i("nested2")),
    )


def test_component_with_tstring() -> None:
    paragraph = Paragraph(
        t"Hello, how {strong('are you')}? Click {Link('here', to='https://example.com')}.",
    )
    assert len(paragraph.children) == 5
    assert isinstance(paragraph.children[3], Link)
    assert paragraph.children[3].attrs["to"] == "https://example.com"
    assert paragraph.to_string(pretty=False) == (
        "<Paragraph>"
          'Hello, how <strong>are you</strong>? '
          'Click <Link to="https://example.com">here</Link>.'
        "</Paragraph>"
    )  # fmt: skip
    assert paragraph.to_html() == (
        "<p>"
        "Hello, how <strong>are you</strong>? Click "
        '<a href="https://example.com" target="_blank">here</a>.'
        "</p>"
    )


def test_escaping_works() -> None:
    """Test that HTML escaping works correctly with t-strings."""
    link = '<a href="https://example.com">test</a>'
    dom = p(t"Hello, how <b>are you</b>? Click {link}.")
    assert dom.to_html() == (
        "<p>Hello, how &lt;b&gt;are you&lt;/b&gt;? "
        'Click &lt;a href="https://example.com"&gt;test&lt;/a&gt;.</p>'
    )


def test_quotes_not_escaped() -> None:
    dom = p("It's alive <3.")
    assert dom.to_html() == "<p>It's alive &lt;3.</p>"


class Markup:
    """An object that is not a string and renders as HTML markup."""

    def __str__(self) -> str:
        return "<b>&</b>"


def test_non_string_children_are_escaped() -> None:
    child: Any = Markup()
    assert div(child).to_html() == "<div>&lt;b&gt;&amp;&lt;/b&gt;</div>"
    assert p(t"Error: {child}").to_html() == ("<p>Error: &lt;b&gt;&amp;&lt;/b&gt;</p>")

    error: Any = ValueError("invalid value '<script>alert(1)</script>'")
    assert p(error).to_html() == (
        "<p>invalid value '&lt;script&gt;alert(1)&lt;/script&gt;'</p>"
    )

    assert div(1, " ", 2.5, " ", True).to_html() == "<div>1 2.5 True</div>"
    assert div(Safe("<b>&</b>")).to_html() == "<div><b>&</b></div>"


def test_blank_children_are_escaped() -> None:
    payload = "<script>alert(1)</script>"
    escaped = "&lt;script&gt;alert(1)&lt;/script&gt;"

    assert Blank(payload).to_html() == escaped
    assert div(Blank(payload)).to_html() == f"<div>{escaped}</div>"
    assert Blank(t"Hi {payload} {b('there')}").to_html() == (
        f"Hi {escaped} <b>there</b>"
    )
    assert Blank(Safe("<b>&</b>"), 1, b("x")).to_html() == "<b>&</b>1<b>x</b>"


class ThemeName(Component[NoChildren, NoAttrs]):
    @override
    def render(self) -> i:
        return i(self.theme.name)


def test_blank_passes_theme_to_children() -> None:
    dom = DarkTheme().use(Blank(ThemeName()))
    assert dom.to_html() == "<i>dark</i>"


def test_non_string_attribute_values_are_escaped() -> None:
    escaped = "&lt;b&gt;&amp;&lt;/b&gt;"
    assert format_attr_value("title", Markup(), is_html=True) == escaped
    assert format_attr_value("title", Markup()) == "<b>&</b>"
    assert format_attr_value("title", Safe("<b>&</b>"), is_html=True) == "<b>&</b>"
    assert format_attr_value("tabindex", 0, is_html=True) == "0"
    assert format_attr_value("title", "", is_html=True) == ""


def iframe_source(text: str) -> str:
    html = iframe(srcdoc=text).to_html()
    return html.removeprefix('<iframe srcdoc="').removesuffix('"></iframe>')


def textarea_source(text: str) -> str:
    html = textarea(text).to_html()
    return html.removeprefix("<textarea>").removesuffix("</textarea>")


class TrustedMarkup:
    """An object that is not a string and implements the ``__html__`` protocol."""

    def __html__(self) -> str:
        return "<b>&amp;</b>"


class TrustedString(str):
    """A string implementing ``__html__`` the way ``markupsafe.Markup`` does."""

    def __html__(self) -> str:
        return str(self)


def test_html_protocol_children_are_not_escaped() -> None:
    child: Any = TrustedMarkup()
    assert div(child).to_html() == "<div><b>&amp;</b></div>"
    assert p(t"Total: {child}").to_html() == "<p>Total: <b>&amp;</b></p>"
    assert div(TrustedString("<i>x</i>")).to_html() == "<div><i>x</i></div>"

    # only the interpolated value is trusted, the text around it is still escaped
    assert p(t"<i>{child}</i>").to_html() == "<p>&lt;i&gt;<b>&amp;</b>&lt;/i&gt;</p>"


def test_string_of_element_is_trusted_only_by_other_libraries() -> None:
    element = p("a & <script>", title="<")
    html = element.__html__()
    text: Any = str(element)
    value: Any

    assert type(html) is type(text.__html__()) is str
    # Templates would write it as it is, also in an attribute
    assert not hasattr(element.to_html(), "__html__")
    assert type(element.to_html() + "") is str
    assert text == html == text.__html__()
    assert hash(text) == hash(html)
    assert json.dumps(text) == json.dumps(html)
    assert pickle.loads(pickle.dumps(text)) == html  # noqa: S301

    # Ludic escapes it like the same text without the type.
    for value, plain in (
        (text, html),
        (element.to_html(), html),
        (f"{element}", html),
        (t"{text}", html),
        (t"{element!s}", html),
        (pickle.loads(pickle.dumps(text)), html),  # noqa: S301
    ):
        assert div(value).to_html() == div(plain).to_html()
        assert div(value, "x").to_html() == div(plain, "x").to_html()
        assert Blank(value).to_html() == Blank(plain).to_html()
        for attr, plain_attr in (
            (value, plain),
            ([value], [plain]),
            ({"x": value}, {"x": plain}),
        ):
            assert format_attr_value("title", attr, is_html=True) == (
                format_attr_value("title", plain_attr, is_html=True)
            )


@pytest.mark.parametrize("make", [iframe_source, textarea_source])
def test_string_of_element_keeps_its_text_escaped_when_decoded(
    make: Callable[[str], str],
) -> None:
    """A browser decodes both, so the source must be escaped once more."""
    element = p("<script>alert(1)</script>")
    for text in (str(element), element.to_html()):
        assert unescape(make(text)) == text


@pytest.mark.parametrize("convert", [str, p.to_html])
def test_text_added_to_string_of_element_is_not_trusted(
    convert: Callable[[Any], str],
) -> None:
    evil = "<script>"
    element = p("a")
    text = convert(element)

    changed = [
        *(text + evil, evil + text, text * 2, text[1:], text.upper()),
        *(f"{element}{evil}", f"{evil}{element}", f"{text:>20}"),
        *("".join([text, evil]), text.join([evil, evil])),
        *("{}{}".format(element, evil), "%s%s" % (element, evil)),  # noqa: UP031, UP032
        *(text.replace("a", evil), re.sub("a", evil, text)),
        *(text.translate({97: evil}), *text.split("a")),
        string.Template("$x$y").substitute(x=element, y=evil),
    ]
    text += evil
    for result in (*changed, text):
        assert type(result) is str, result


def test_only_html_of_element_is_trusted() -> None:
    """Some operations return the same object if there is nothing to change."""
    element = p("a")
    text = str(element)

    for result in (
        *(text, f"{element}", "{}".format(element), "%s" % element),  # noqa: UP031, UP032
        *(text + "", text * 1, text[:], text.strip(), text.replace("x", "<")),
        *(text.format(), text.format_map({}), *text.partition("x"), "".join([text])),
    ):
        assert type(result) is str or result == element.to_html()


def test_safe_implements_html_protocol() -> None:
    assert Safe("<b>&</b>").__html__() == "<b>&</b>"


def test_escape_flag_without_html_protocol() -> None:
    class Raw:
        escape = False

        def __str__(self) -> str:
            return "<b>&</b>"

    child: Any = Raw()
    assert div(child).to_html() == "<div><b>&</b></div>"


def test_html_protocol_does_not_apply_to_attribute_values() -> None:
    value = TrustedString("<b>&</b>")
    assert format_attr_value("title", value, is_html=True) == (
        "&lt;b&gt;&amp;&lt;/b&gt;"
    )
    assert div("x", title=value).to_html() == (
        '<div title="&lt;b&gt;&amp;&lt;/b&gt;">x</div>'
    )


def test_attribute_value_cannot_break_out_of_quotes() -> None:
    payload = "x\" ' autofocus onfocus=alert(1) y='"
    escaped = "x&quot; ' autofocus onfocus=alert(1) y='"

    assert div("x", title=payload).to_html() == f'<div title="{escaped}">x</div>'
    assert div("x", classes=[payload]).to_html() == f'<div class="{escaped}">x</div>'
    assert div("x", style={"color": Safe(payload)}).to_html() == (
        f'<div style="color:{escaped}">x</div>'
    )
    assert div("x", dataset={"key": payload}).to_html() == (
        f'<div data-key="{escaped}">x</div>'
    )
    assert div("x", attrs={"data_key": payload}).to_html() == (
        f'<div data_key="{escaped}">x</div>'
    )
    assert div("x", title=Safe(payload)).to_html() == (
        f'<div title="{escaped}">x</div>'
    )
    assert style("a{}", media=payload).to_html() == (
        f'<style media="{escaped}">\na{{}}\n</style>'
    )


def test_attribute_value_with_double_quotes() -> None:
    dom = div("x", hx_vals='{"name": "O\'Brien"}')
    assert dom.to_html() == (
        '<div hx-vals="{&quot;name&quot;: &quot;O\'Brien&quot;}">x</div>'
    )
    assert dom.to_string(pretty=False) == dom.to_html()


@pytest.mark.parametrize(
    "name",
    ["x onclick", "x\tonclick", "x\nonclick", 'x"', "x'", "x>", "x<", "x/", "x=y"],
)
def test_invalid_attribute_name_is_rejected(name: str) -> None:
    cases: list[dict[str, Any]] = [
        {name: "v"},
        {"attrs": {name: "v"}},
        {"dataset": {name: "v"}},
    ]
    for attrs in cases:
        with pytest.raises(ValueError, match="Invalid character .* in attribute name"):
            div("x", **attrs).to_html()


def test_special_attribute_names_are_allowed() -> None:
    dom = div(
        "x",
        attrs={
            "@click": "a",
            ":class": "b",
            "x-on:click.prevent": "c",
            "data-on-click__debounce.500ms": "d",
            "_": "e",
        },
    )
    assert dom.to_html() == (
        '<div @click="a" :class="b" x-on:click.prevent="c" '
        'data-on-click__debounce.500ms="d" _="e">x</div>'
    )


def test_attributes() -> None:
    assert format_attrs({"checked": False}, is_html=True) == {}
    assert format_attrs({"checked": True}, is_html=True) == {"checked": "checked"}
    assert format_attrs({"async_": True}, is_html=True) == {"async": "async"}
    assert format_attrs({"hx_boost": True}, is_html=True) == {"hx-boost": "true"}

    assert format_attrs({"on_click": "test"}) == {"onclick": "test"}
    assert format_attrs({"hx_boost": True}) == {"hx-boost": "true"}
    assert format_attrs({"for_": "value"}) == {"for": "value"}
    assert format_attrs({"class_": "a b c"}) == {"class": "a b c"}
    assert format_attrs({"class_": "a b c", "classes": ["more", "classes"]}) == {
        "class": "a b c more classes"
    }

    assert format_attrs(
        {
            "hx_on_htmx_before_request": "alert('test')",
            "hx_on__after_request": "alert('test2')",
        }
    ) == {
        "hx-on-htmx-before-request": "alert('test')",
        "hx-on--after-request": "alert('test2')",
    }
    assert format_attrs(
        {"hx-on:htmx:before-request": "alert('Making a request!')"}
    ) == {"hx-on:htmx:before-request": "alert('Making a request!')"}


def test_raw_attrs() -> None:
    """Test that raw attrs are not converted (for libraries like Datastar)."""
    # Basic raw attrs without conversion
    assert format_attrs({"attrs": {"data_store": "value"}}) == {"data_store": "value"}
    assert format_attrs({"attrs": {"data-store_foo": "bar"}}) == {
        "data-store_foo": "bar"
    }

    # Combination of regular and raw attrs
    assert format_attrs({"class_": "test", "attrs": {"data_store": "value"}}) == {
        "class": "test",
        "data_store": "value",
    }

    # Multiple raw attrs
    assert format_attrs(
        {"attrs": {"data_store": "value", "data-signal_test": "signal"}}
    ) == {"data_store": "value", "data-signal_test": "signal"}

    # Raw attrs with dataset attrs
    assert format_attrs(
        {"dataset": {"foo": "bar"}, "attrs": {"data_store": "value"}}
    ) == {"data-foo": "bar", "data_store": "value"}

    # Raw attrs should still format boolean values
    assert format_attrs({"attrs": {"data_store": True}}) == {"data_store": "true"}
    assert format_attrs({"attrs": {"data_store": True}}, is_html=True) == {
        "data_store": "data_store"
    }

    # Raw attrs should handle different value types
    assert format_attrs({"attrs": {"data_count": 42}}) == {"data_count": "42"}
    assert format_attrs({"attrs": {"data_items": ["a", "b", "c"]}}) == {
        "data_items": "a b c"
    }

    # Raw attrs with same key as converted regular attr (concatenation)
    assert format_attrs({"class_": "btn", "attrs": {"class": "extra"}}) == {
        "class": "btn extra"
    }


def test_raw_attrs_validation() -> None:
    """Test that attrs parameter validates type correctly."""
    import pytest

    # Should raise TypeError if attrs is not a dict
    with pytest.raises(
        TypeError, match="The 'attrs' parameter must be a dict, got str"
    ):
        format_attrs({"attrs": "not a dict"})

    with pytest.raises(
        TypeError, match="The 'attrs' parameter must be a dict, got list"
    ):
        format_attrs({"attrs": ["foo", "bar"]})

    with pytest.raises(
        TypeError, match="The 'attrs' parameter must be a dict, got int"
    ):
        format_attrs({"attrs": 123})

    # None should be treated as no attrs (not raise an error)
    # This is handled by the walrus operator check
    assert format_attrs({"attrs": None}) == {}


def test_dataset_attrs_validation() -> None:
    """Test that dataset parameter validates type correctly."""
    import pytest

    # Should raise TypeError if dataset is not a dict
    with pytest.raises(
        TypeError, match="The 'dataset' parameter must be a dict, got str"
    ):
        format_attrs({"dataset": "not a dict"})

    with pytest.raises(
        TypeError, match="The 'dataset' parameter must be a dict, got list"
    ):
        format_attrs({"dataset": ["foo", "bar"]})

    with pytest.raises(
        TypeError, match="The 'dataset' parameter must be a dict, got int"
    ):
        format_attrs({"dataset": 123})

    # None should be treated as no dataset (not raise an error)
    assert format_attrs({"dataset": None}) == {}


@pytest.mark.parametrize(
    ("dom", "expected"),
    [
        (iframe(sandbox=""), '<iframe sandbox=""></iframe>'),
        (img(src="a.png", alt=""), '<img src="a.png" alt="">'),
        (area(href="/a", alt=""), '<area href="/a" alt="">'),
        (option("Choose", value=""), '<option value="">Choose</option>'),
        (a("x", href="/a", download=""), '<a href="/a" download="">x</a>'),
        (area(alt="x", download=""), '<area alt="x" download="">'),
        (p("x", lang=""), '<p lang="">x</p>'),
        (p("x", title=""), '<p title="">x</p>'),
        (input(value="", type="checkbox"), '<input value="" type="checkbox">'),
        (input(type="radio", value=""), '<input type="radio" value="">'),
        (input(type="submit", value=""), '<input type="submit" value="">'),
        (input(type="reset", value=""), '<input type="reset" value="">'),
        (img(attrs={"alt": ""}), '<img alt="">'),
        (
            input(attrs={"type": "Checkbox", "value": ""}),
            '<input type="Checkbox" value="">',
        ),
        (Option("Choose", value=""), '<option value="">Choose</option>'),
    ],
)
def test_empty_value_with_its_own_meaning_is_rendered(
    dom: BaseElement, expected: str
) -> None:
    assert dom.to_html() == expected


@pytest.mark.parametrize(
    "dom",
    [
        div(class_="", id="", role="", hx_get="", hx_vals="", aria_label=""),
        div(classes=[], style={}, dataset={"a": ""}, attrs={"x-data": "", "alt": ""}),
        a(href="", target="", rel=""),
        button(value=""),
        iframe(src="", srcdoc="", allow=""),
        img(src="", srcset=""),
        input(value=""),
        input(type="text", value="", alt="", placeholder="", pattern=""),
        input(type="hidden", value=""),
        option(label=""),
        # False always leaves the attribute out
        iframe(attrs={"sandbox": False}),
        img(attrs={"alt": False}),
        option(attrs={"value": False}),
        p(attrs={"lang": False, "title": False}),
    ],
)
def test_other_empty_values_are_not_rendered(dom: BaseElement) -> None:
    assert '=""' not in dom.to_html()


def test_empty_value_does_not_change_merged_attributes() -> None:
    assert img(alt="", attrs={"alt": "A cat"}).to_html() == '<img alt="A cat">'
    assert img(alt="A cat", attrs={"alt": ""}).to_html() == '<img alt="A cat">'


def test_catalog_does_not_render_empty_values() -> None:
    for dom in (
        InputField(name="query", value=""),
        InputField(name="agree", type="checkbox"),
        SelectField(Option("One", value="1"), name="number"),
        TextAreaField("", name="text"),
        Link("Home", to="/"),
    ):
        assert '=""' not in dom.to_html()


def test_aliased_attrs_contain_empty_values_with_their_own_meaning() -> None:
    assert img(alt="", class_="").aliased_attrs == {"alt": ""}


def test_none_is_not_rendered() -> None:
    cases: list[tuple[dict[str, Any], dict[str, str]]] = [
        ({"id": None, "class_": None, "aria_label": None}, {}),
        ({"hx_get": None, "hx_boost": None}, {}),
        ({"attrs": {"x-data": None, "class": None}}, {}),
        ({"dataset": {"a": None, "b": 0}}, {"data-b": "0"}),
        ({"dataset": None, "attrs": None}, {}),
        ({"class_": "a", "classes": [None, "b", None]}, {"class": "a b"}),
        ({"classes": [None]}, {}),
        ({"style": {"color": None, "margin": 0}}, {"style": "margin:0"}),
        ({"style": {"color": None}}, {}),
        # An empty string has a meaning of its own here, None does not
        ({"lang": None, "title": None}, {}),
        ({"attrs": {"title": None}}, {}),
        # Text which only looks like None
        ({"id": "None"}, {"id": "None"}),
    ]
    for attrs, expected in cases:
        assert format_attrs(attrs) == expected
        assert format_attrs(attrs, is_html=True) == expected


def test_none_is_not_rendered_on_elements() -> None:
    none: dict[str, Any] = {"alt": None, "sandbox": None, "value": None}
    assert img(src="a.png", **none).to_html() == '<img src="a.png">'
    assert iframe(src="/a", **none).to_html() == '<iframe src="/a"></iframe>'
    assert input(type="checkbox", **none).to_html() == '<input type="checkbox">'
    assert "None" not in InputField(name="query", **none).to_html()


def test_false_renders_only_where_htmx_knows_it() -> None:
    for name in ("boost", "history", "push_url", "replace_url", "validate"):
        attrs: dict[str, Any] = {f"hx_{name}": False}
        expected = f'<div hx-{name.replace("_", "-")}="false">x</div>'
        assert div("x", **attrs).to_html() == expected
    inherited = div("x", attrs={"hx-boost:inherited": False})
    assert inherited.to_html() == '<div hx-boost:inherited="false">x</div>'

    # htmx would ask for the page "/false"
    others: dict[str, Any] = {
        "hx_get": False,
        "hx_swap_oob": False,
    }
    assert div("x", **others).to_html() == "<div>x</div>"
    custom: dict[str, Any] = {"custom": "1"}
    assert div("x", **others, **custom).to_html() == '<div custom="1">x</div>'
    assert div("x", attrs={"hx-get:inherited": False}).to_html() == "<div>x</div>"
    assert div("x", hx_swap_oob=True).to_html() == '<div hx-swap-oob="true">x</div>'


def test_css_properties_with_underscores() -> None:
    styles: Any = {"background_color": "red", "--my_gap": "1px", "color": None}
    expected = '<p style="background-color:red;--my_gap:1px"></p>'
    assert p(style=styles).to_html() == expected
    assert p(attrs={"style": styles}).to_html() == expected
    # Other dictionaries do not have names of CSS properties
    assert format_attr_value("data-x", {"a_b": 1}) == "a_b:1"

    css_styles: Any = {
        ".card": {"background_color": "red", "--my_gap": "1px"},
        "@media print": {"p": {"font_size": 1}},
    }
    css = style(css_styles).to_html()
    assert ".card { background-color: red; --my_gap: 1px; }" in css
    assert "p { font-size: 1; }" in css


def test_htmx_values_are_json() -> None:
    values: Any = {
        "id": 5,
        "name": 'a "b" & <c>',
        "text": t"{1} <",
        "no": None,
        "ok": True,
    }
    result = {**values, "text": "1 <"}
    for key in ("hx-vals", "hx-headers", "hx-vals:inherited"):
        html = button("x", attrs={key: values}).to_html()
        assert html.count('"') == 2
        assert "<c>" not in html
        assert json.loads(unescape(html.split('"')[1])) == result
    assert button("x", hx_vals={"a": 1}).to_html() == (
        '<button hx-vals="{&quot;a&quot;: 1}">x</button>'
    )
    assert button("x", hx_headers={"X-A": "ž"}).aliased_attrs == {
        "hx-headers": '{"X-A": "\\u017e"}'
    }
    assert button("x", hx_vals={}, hx_headers={}).to_html() == "<button>x</button>"


def test_htmx_values_in_a_text_stay_as_they_are() -> None:
    for text in ('{"a": 1}', "js:{a: getValue()}"):
        dom = button("x", hx_vals=text, hx_headers=text)
        assert dom.aliased_attrs == {"hx-vals": text, "hx-headers": text}


@pytest.mark.parametrize(
    ("value", "error", "reason"),
    [
        ({"a": {1}}, TypeError, "set cannot be written in JSON.*sorted"),
        ({(1, 2): 1}, TypeError, "keys must be"),
        ({"a": float("nan")}, ValueError, "not JSON compliant"),
    ],
)
def test_htmx_values_unknown_to_json(
    value: Any, error: type[Exception], reason: str
) -> None:
    with pytest.raises(error, match=f"'hx-vals' cannot be written as JSON: .*{reason}"):
        button("x", hx_vals=value).to_html()


def test_false_in_classes_is_left_out() -> None:
    classes: Any = ["btn", False, None, "big"]
    assert p(classes=classes).to_html() == '<p class="btn big"></p>'
    assert p(class_="a", classes=classes).to_html() == '<p class="a btn big"></p>'
    assert Paragraph("x", classes=classes).to_html() == '<p class="btn big">x</p>'
    assert classes == ["btn", False, None, "big"]
    empty: list[Any] = ["", t"", Safe(""), False, None]
    assert p(classes=["a", *empty]).to_html() == '<p class="a"></p>'
    assert Paragraph("x", classes=["", "a"]).to_html() == '<p class="a">x</p>'
    assert p(classes=empty).to_html() == "<p></p>"
    # It can be a value elsewhere
    assert format_attr_value("data-x", [True, False]) == "True False"


@pytest.mark.parametrize(
    ("key", "name"),
    [
        *((name, name) for name in ("contenteditable", "draggable", "spellcheck")),
        *(
            (f"aria_{name}", f"aria-{name}")
            for name in ("checked", "expanded", "pressed", "selected")
        ),
    ],
)
def test_attributes_with_true_and_false_as_keywords(key: str, name: str) -> None:
    for value, text in ((True, "true"), (False, "false")):
        expected = f'<div {name}="{text}"></div>'
        attrs: dict[str, Any] = {key: value}
        custom: dict[str, Any] = {"custom": ""}
        assert div(**attrs).to_html() == expected
        assert div(attrs={name: value}).to_html() == expected
        assert div(**attrs, **custom).to_html() == expected
        assert div(**attrs).aliased_attrs == {name: text}
    none: dict[str, Any] = {key: None}
    assert div(**none).to_html() == "<div></div>"


def test_false_leaves_out_other_aria_attributes() -> None:
    attrs: Any = {"aria_label": False, "aria_hidden": False, "aria_current": False}
    assert div(**attrs).to_html() == "<div></div>"
