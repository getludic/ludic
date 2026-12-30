"""Values of users in JavaScript, JSON, CSS and srcdoc: they are data and never code.

The functions are checked by what they write, because these tests run without a browser.
"""

import json
import random
import re
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from datetime import date
from decimal import Decimal
from enum import Enum
from html import escape, unescape
from pathlib import PurePosixPath
from string.templatelib import Interpolation, Template
from typing import Any, cast
from uuid import UUID

import pytest

from ludic import compiled
from ludic.catalog.typography import Link
from ludic.contexts import (
    _MAX_CACHED_NAME,
    SCRIPT_URL_START,
    _get_language,
    ascii_except,
    format_css,
    format_js,
    format_url,
    get_language,
    is_script_url,
)
from ludic.html import (
    a,
    b,
    button,
    div,
    embed,
    form,
    iframe,
    object,
    p,
    script,
    style,
    svg,
)
from ludic.styles import format_styles
from ludic.types import JavaScript, Safe

# Without types, because attributes of other libraries are not declared
anydiv: Any = div

HOSTILE = [
    *("'", '"', "`", "${x}", "{", "}", "\\", "\n", "\r", "\u2028", "</script>", "<!--"),
    *("*/", "//", "&#39;", "&quot;", "]", ")", "(", ";", ":", "@", "=", "`${", "--"),
    *("url(", "/*", "\\\n", "\\27 ", "\0", "\f", "a", "é", "1", " ", "🐎", "__proto__"),
]
# What a value in a text may have: letters, digits, spaces and escapes
JS_TEXT = re.compile("(?:[\\w \x80-\U0010ffff]|\\\\u[0-9a-f]{4})*")
CSS_TEXT = re.compile("(?:[\\w\x80-\U0010ffff-]|\\\\[0-9a-f]{1,6} )*")


def get_texts() -> list[str]:
    rng = random.Random(1)  # noqa: S311
    texts = ["".join(rng.choices(HOSTILE, k=rng.randrange(1, 6))) for _ in range(500)]
    return HOSTILE + texts


def read_js(text: str) -> Any:
    return json.loads(f'"{text}"')


def read_css(text: str) -> str:
    return re.sub(r"\\([0-9a-f]+) ", lambda match: chr(int(match[1], 16)), text)


def split(template: Template, format: Any) -> str:
    """Get how the only value of the template was written."""
    before, after = template.strings
    code = format(template)
    assert code.startswith(before)
    assert code.endswith(after)
    return cast(str, code[len(before) : len(code) - len(after)])


# JavaScript


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("f('", "')"),
        ('f("', '")'),
        ("f(`", "`)"),
        ("f(`${a}`, `${ {a: `}`}.a } ", "`)"),
        ("f('it\\'s ", "')"),
        ("/* it's */ f('", "')"),
        ("/* ", " */"),
        ("// ", "\nf()"),
        ("<!-- ", "\nf()"),
        ("// don't\nf('", "')"),
        ("a / 2; f('", "'); 3 / 4"),
        ("(a) / 2; f('", "'); 3 / 4"),
        ("i++ / 2; f('", "'); 3 / 4"),
        ("/['\"`]/.test(b); f('", "')"),
        ("if (a) /'/.test(b); f('", "')"),
        ("if ((a + ')') && (b)) /'/.test(b); f('", "')"),
        ("{ a }; /'/.test(b); { /'/ } /'/; f('", "')"),
        ("a = {b: {}} / 1; f('", "'); 3 / 4"),
        ("return /[/'\"]/.test(b) + '", "'"),
        ("/^a", "/.test(b)"),
        ("f(/[", "]/)"),
        ("/", "/.test(b)"),
    ],
)
def test_value_in_a_text_of_javascript(before: str, after: str) -> None:
    for value in get_texts():
        value_part = Interpolation(value, "value", None, "")
        text = split(Template(before, value_part, after), format_js)
        assert JS_TEXT.fullmatch(text), text
        assert read_js(text) == value


@pytest.mark.parametrize(
    ("before", "after"),
    [
        *(("f(", ")"), ("f(`${", "}`)"), ("f(`${ {a: {b: 1}}.a + ", "}`)")),
        *(("f('a', ", ", 'b')"), ("a = 6 / ", " / 2"), ("/* ' */ f(", ")")),
        *(("a = /'/;\nb = ", ""), ("a = (1) / ", ""), ("{a: ", "}")),
    ],
)
def test_text_in_code_is_always_a_string(before: str, after: str) -> None:
    like_values = [
        "123",
        "1e5",
        "true",
        "null",
        '{"a": 1}',
        "[1]",
        '"a"',
        "12345678901",
    ]
    for value in get_texts() + like_values:
        value_part = Interpolation(value, "value", None, "")
        text = split(Template(before, value_part, after), format_js)
        assert text[0] == text[-1] == '"'
        assert JS_TEXT.fullmatch(text[1:-1]), text
        assert json.loads(text) == value


@pytest.mark.parametrize(
    "value",
    [
        *(1, -1.5, True, None, 10**20, [], {}, [1, ["a'b", None]], ("a", 1)),
        {"a": {"b<": ["</script>", False]}, "é": "'"},
    ],
)
def test_data_is_written_as_json(value: Any) -> None:
    code = format_js(t"f({value})")
    assert json.loads(code[2:-1]) == json.loads(json.dumps(value))
    assert not re.search(r"['<>&`]", code)


def test_other_values_in_javascript() -> None:
    class Name:
        def __str__(self) -> str:
            return "a'b"

    text = r'"a\u0027b"'
    assert format_js(t"f({Name()}, {[Name()]})") == f"f({text}, [{text}])"
    assert format_js(t"x.innerHTML = {b('1')}") == (
        r'x.innerHTML = "\u003cb\u003e1\u003c\u002fb\u003e"'
    )
    assert format_js(t"f({ {1: 'a', None: [t'{1}-{2}']} })") == (
        r'f({"1": "a", "null": ["1\u002d2"]})'
    )
    # Not a prototype, which has a meaning
    data = {"__proto__": {"__proto__": 1}}
    assert format_js(t"{data}") == '{["__proto__"]: {["__proto__"]: 1}}'
    assert format_js(t"{data}", is_json=True) == json.dumps(data)
    with pytest.raises(ValueError, match="not JSON compliant"):
        format_js(t"{float('nan')}", is_json=True)


class Plain:
    pass


@pytest.mark.parametrize(
    ("value", "advice"),
    [
        *(({1}, "sorted"), (frozenset("a"), "sorted"), ({}.keys(), "list")),
        *((iter([1]), "list"), ((i for i in "a"), "list"), (range(2), "list")),
        *((b"a", "decode"), (len, "Call it"), (Plain, "Call it")),
        (Plain(), "a dictionary with its data"),
    ],
)
def test_value_without_a_text_of_its_own_is_an_error(value: Any, advice: str) -> None:
    name = type(value).__name__
    for template in (t"f({value})", t"f({[value]})", t"f({ {'a': value} })"):
        with pytest.raises(
            TypeError, match=f"^{name} cannot be .* JavaScript.*{advice}"
        ):
            format_js(template)
        with pytest.raises(TypeError, match=f"^{name} cannot be written in JSON"):
            format_js(template, is_json=True)
    with pytest.raises(TypeError, match=advice):
        script(t"f({value})")
    # It was asked for the text here
    assert format_js(t"'{value}'") == format_js(t"{value!r}").replace('"', "'")


def test_value_with_a_text_of_its_own() -> None:
    color = Enum("color", {"RED": "red"})
    uuid = UUID(int=1)
    values = [date(2026, 1, 2), Decimal("1.10"), uuid, PurePosixPath("/a"), color.RED]
    data = ["2026-01-02", 1.1, str(uuid), "/a", "color.RED"]
    assert json.loads(format_js(t"{values}")) == data


def test_empty_text_in_a_regular_expression() -> None:
    """Without a pattern, it would be a comment."""
    assert format_js(t"/{''}/.test(x)") == "/(?:)/.test(x)"
    assert format_js(t"f(/{''}{'a'}{''}/)") == "f(/(?:)a/)"
    assert format_js(t"a = 1 /{2}") == "a = 1 /2"
    assert format_js(t"f(/a{''}/, '/{''}')") == "f(/a/, '/')"


def test_conversions_in_javascript() -> None:
    name, price = "a'b", 1.5
    text = r"a\u0027b"
    # People write !r to get quotes, which the value gets anyway
    assert (
        format_js(t"f({name!r}, '{name!r}', {[1]!r})")
        == f"f(\"{text}\", '{text}', [1])"
    )
    assert format_js(t"f({name!s}, {name:>4})") == f'f("{text}", " {text}")'
    assert format_js(t"f({price:.2f}, '{price:.2f}')") == r"f(1.50, '1\u002e50')"
    assert format_js(t"f({1000:,}, {7:03})") == r'f("1\u002c000", "007")'


def test_only_javascript_is_code() -> None:
    assert format_js(t"f({JavaScript('x + 1')}, {t'{JavaScript("y")}'})") == (
        "f(x + 1, y)"
    )
    # HTML from a user without dangerous tags is safe as HTML, but it is not code
    assert format_js(t"f({Safe('x()')})") == r'f("x\u0028\u0029")'
    assert format_js(t"f({JavaScript('x')!s})") == 'f("x")'


def test_nested_tstring_in_javascript() -> None:
    name = "a'b"
    text = r"a\u0027b"
    assert format_js(t"f({t'g({name})'})") == f'f(g("{text}"))'
    assert format_js(t"f('{t'{name}'}')") == f"f('{text}')"


def test_value_cannot_complete_a_tag_or_an_entity() -> None:
    assert format_js(t"x = '</{'script'}>'") == r"x = '</\u0073cript>'"
    assert format_js(t"x = '<s{'cript'}>'") == r"x = '<s\u0063ript>'"
    assert format_js(t"x = '</{'s'}{'cript'}>'") == r"x = '</\u0073cript>'"
    assert format_js(t"x = '&{'quot'}'") == r"x = '&\u0071uot'"


def test_backslash_before_a_value() -> None:
    """An empty value would leave the backslash for the quote."""
    assert format_js(t"f('\\{''}', {'a'}')") == "f('\\', a')"
    assert format_js(t"f('\\{'b'}', {'a'})") == "f('\\b', \"a\")"


def test_long_script_with_many_values_is_fast() -> None:
    code = "f(a / 2, 'it\\'s', `${b}`) // don't\n" * 60
    for before, after in (("", ""), ("x = `", "`"), ("x = '", "'"), ("/*", "*/")):
        parts = [part for _ in range(400) for part in (code, Interpolation("'", ""))]
        start = time.perf_counter()
        format_js(Template(before, *parts, after))
        format_css(Template(before, *parts, after))
        assert time.perf_counter() - start < 2  # Usually 0.02 s


@pytest.mark.parametrize(
    "code",
    [
        "a = stats.new / b.total; f(",
        "a = stats?.in / 2; f(",
        "a = stats. of / 2; f(",
        "a = stats./* a */delete / 2; f(",
        "a = this.#return / 2; f(",
        "a = b.$case / 2; f(",
        "a = b.if(c) / 2; f(",
        "a = b" + " " * 300 + "/ 2; f(",
        "a = b\ufeff/ 2; f(",
        "/[a/\"']/.test(b); f(",
        "/[a\\]/\"']/.test(b); f(",
        "a = b instanceof /'/; f(",
        "export default /'/; f(",
        "a = [...typeof /'/]; f(",
        "null/ /'/; f(",
    ],
)
def test_slash_after_a_name(code: str) -> None:
    template = Template(code, Interpolation("new del", ""), ")")
    assert format_js(template) == f'{code}"new del")'


def test_value_in_a_class_of_a_regular_expression() -> None:
    assert format_js(t"""/[{"a"}/"']/.test(b) || f({"a'"})""") == (
        """/[a/"']/.test(b) || f("a\\u0027")"""
    )
    assert format_js(t"/[{']/'}{'a'}/]/ + {'b'}") == '/[\\u005d\\u002fa/]/ + "b"'


@pytest.mark.parametrize(
    "code",
    [
        *("f = function() {} / 2; f('", "a = {} /'/; f('", "a = b\n++/'/.c; f('"),
        *("a = of / 2; f('", "a = await / 2; f('", "a <!-- b\nf('", "a\n--> b\nf('"),
        *("}; f('", "let a\n/'/.c; f('", "let a // b\n/ 2; f('", "a /*\n*/ / 2; f('"),
        *("let a\u2028/'/.c; f('", "break \r\n  /'/.c; f('"),
    ],
)
def test_space_is_escaped_after_a_guess(code: str) -> None:
    template = Template(code, Interpolation("new del", ""), "'")
    assert format_js(template).startswith(code)
    assert " " not in format_js(template)[len(code) :]


def test_other_spaces_of_javascript_are_always_escaped() -> None:
    for char in "\xa0\u1680\u2000\u200a\u2028\u2029\u202f\u205f\u3000\ufeff":
        value = f"new{char}del"
        assert format_js(t"f('{value}')") == f"f('new\\u{ord(char):04x}del')"
    assert format_js(t"greet({'Bob Smith'})") == 'greet("Bob Smith")'


def test_numbers_and_dictionaries_next_to_code() -> None:
    price = Decimal("9.90")
    assert format_js(t"f({price} + 1, {[price]}, {price:.1f})") == (
        "f(9.90 + 1, [9.90], 9.9)"
    )
    assert format_js(t"f({Decimal('NaN')}, {Decimal('-Infinity')})") == (
        "f(NaN, -Infinity)"
    )
    with pytest.raises(ValueError, match="not JSON compliant"):
        format_js(t"{Decimal('NaN')}", is_json=True)
    assert format_js(t"10 -{-5} - {-5} -{-1.5:.1f}") == "10 - -5 - -5 - -1.5"
    assert format_js(t"() => { {'a': 1} }; a = {{}} =>{ {} }") == (
        '() => ({"a": 1}); a = {} =>({})'
    )
    assert format_js(t"{5}.toFixed(2) + {-5}.toFixed() + {1.5}.toFixed()") == (
        "(5).toFixed(2) + (-5).toFixed() + 1.5.toFixed()"
    )
    assert format_js(t"load{5}.show(); a = {5}.5 + {1}.{2}") == (
        "load5.show(); a = 5.5 + 1.2"
    )


def test_code_inside_of_data() -> None:
    code = JavaScript("() => a > b")
    data = {"toggle": code, "list": [code, "() => 1"]}
    text = r"\u0028\u0029 \u003d\u003e 1"
    result = f'{{"toggle": {code}, "list": [{code}, "{text}"]}}'
    assert format_js(t"{data}") == result
    assert anydiv(x_data=data).aliased_attrs == {"x-data": result}
    for value in ({"a": code}, [code], t"{[code]}"):
        with pytest.raises(TypeError, match=r"JSON has only data.*js:"):
            anydiv(hx_vals=value).to_html()
    assert anydiv(hx_vals=t"js:{ {'a': JavaScript('b()')} }").aliased_attrs == {
        "hx-vals": 'js:{"a": b()}'
    }


# Elements and attributes with JavaScript


@pytest.mark.parametrize(
    ("name", "language"),
    [
        *(("onclick", "js"), ("ONCLICK", "js"), ("oncut", "js"), ("on-custom", "js")),
        *(("hx-on:click", "js"), ("hx-on--load", "js"), ("hx-on", "js")),
        *(("hx-live", "js"), ("hx-live:class.active", "js"), ("hx-lively", None)),
        *(("data-hx-on:click", "js"), ("hx-vars", "js"), ("hx-request", "js")),
        *(("hx-vals", "json"), ("hx-vals:inherited", "json"), ("hx-headers", "json")),
        *(("data-hx-vals", "json"), ("@click", "js"), (":class", "js")),
        *(("x-data", "js"), ("x-init", "js"), ("x-show", "js"), ("x-text", "js")),
        *(("x-html", "js"), ("x-model.lazy", "js"), ("x-bind:class", "js")),
        *(("x-on:click.prevent", "js"), ("x-if", "js"), ("x-for", "js")),
        *(("x-effect", "js"), ("x-id", "js"), ("style", "css"), ("srcdoc", "html")),
        *(("x-target", None), ("x-target.push", None), ("x-merge.transition", None)),
        *(("x-target:dynamic", "js"), ("x-target.push:dynamic", "js")),
        *(("x-merge.a:dynamic", "js"), ("x-merge:dynamic.a", "js")),
        *(("x-ref:dynamic", "js"), ("x-teleport:dynamic", "js")),
        *(("x-ref", None), ("x-transition:enter", None), ("x-mask", None)),
        *(("x-cloak", None), ("x-sort:group", None), ("x-collapse.min.9px", None)),
        # Unknown directives are code
        *(("x-tooltip", "js"), ("x-mask:dynamic", "js"), ("x-sort:config", "js")),
        *(("x-datafile", "js"), ("x-refs", "js"), ("X-DATA", "js"), ("STYLE", "css")),
        *(
            ("x-teleport", None),
            ("once", None),
            ("only", None),
            ("hx-get", "htmx"),
            ("hx-confirm:inherited", "htmx"),
            ("hx-target", None),
        ),
        *(("class", None), ("title", None), ("data-on", None), ("styles", None)),
    ],
)
def test_language_of_an_attribute(name: str, language: str | None) -> None:
    assert get_language(name) == language


def test_long_names_of_attributes_are_not_kept_in_memory() -> None:
    for length, kept in ((_MAX_CACHED_NAME, 1), (_MAX_CACHED_NAME + 1, 0), (50_000, 0)):
        name = "x-" + "a" * (length - 2)
        _get_language.cache_clear()
        expected = f'<div {name}="f(&quot;a&quot;)"></div>'
        assert div(attrs={name: t"f({'a'})"}).to_html() == expected
        assert get_language(name) == "js"
        assert get_language("a" * length) is None
        assert _get_language.cache_info().currsize == 2 * kept


def test_script() -> None:
    name = "</script>'"
    text = r"\u003c\u002fscript\u003e\u0027"
    code = f"<script>f('{text}', \"{text}\", [1])</script>"
    assert script(t"f('{name}', {name}, {[1]})").to_html() == code
    assert script([t"f('{name}', {name}, {[1]})"]).to_html() == code
    assert script(item for item in [t"f('{name}', {name}, {[1]})"]).to_html() == code
    assert script("a < b").to_html() == "<script>a &lt; b</script>"
    assert script(JavaScript("a < b")).to_html() == "<script>a < b</script>"


def test_children_of_a_script_are_one_code() -> None:
    value = " in new del in "
    assert script('save("', t"{value}", '")').to_html() == (
        f'<script>save("{value}")</script>'
    )
    children: Any = ['f("', ["b", t"{value}"]]
    assert script(children, t"', {'a'}\", {'b'})").to_html() == (
        f'<script>f("b{value}\', a", "b")</script>'
    )
    assert script("a > '", t"{'b'}", "'").to_html() == "<script>a &gt; 'b'</script>"
    code = anydiv(on_click=['save("', t"{value}", '")']).aliased_attrs["onclick"]
    assert code == f'save(" {value} ")'


def test_spaces_in_a_script_with_another_type() -> None:
    for type in (None, "", "module", "text/javascript", "application/ld+json"):
        assert '"a b"' in script(t"f({'a b'})", type=cast(Any, type)).to_html()
    for type in ("text/babel", "text/typescript", "text/plain"):
        assert '"a\\u0020b"' in script(t"f({'a b'})", type=type).to_html()


@pytest.mark.parametrize(
    "type",
    [
        *("text/markdown",),
        *("text/x-handlebars-template", "text/x-handlebars", "text/html"),
        *("x-tmpl-mustache", "text/x-mustache", "text/x-jquery-tmpl", "x-tmpl"),
    ],
)
def test_script_with_a_template_has_texts(type: str) -> None:
    html = script(t"<b>{'<x>'}</b>", type=type).to_html()
    assert "&lt;b&gt;&lt;x&gt;&lt;/b&gt;" in html


@pytest.mark.parametrize(
    "attrs",
    [
        *({}, {"type": None}, {"type": False}, {"type": ""}, {"type": t""}),
        *({"type": t"module"}, {"type": t"{'module'}"}, {"type": Safe("mod&#117;le")}),
        *({"attrs": {"type": t"module"}}, {"TYPE": t"module"}),
        # Browsers take the first one
        {"type": "module", "attrs": {"TYPE": "text/template"}},
    ],
)
def test_type_of_a_script_is_read_like_in_browsers(attrs: dict[str, Any]) -> None:
    code = script(t"greet({'alert(1)'}) ({'a b'})", **attrs).to_html()
    assert code.endswith('>greet("alert\\u00281\\u0029") ("a b")</script>')


@pytest.mark.parametrize(
    ("type", "content"),
    [
        (t"application/json", '"a\\u0028\\u003cb"'),
        (t"application/{'ld+json'}", '"a\\u0028\\u003cb"'),
        (t"text/template", "a(&lt;b"),
        (t"text/{t'{"x-handlebars"}'}", "a(&lt;b"),
    ],
)
def test_tstring_as_the_type_of_a_script(type: Template, content: str) -> None:
    for attrs in ({"type": type}, {"attrs": {"type": type}}, {"Type": type}):
        attributes: dict[str, Any] = attrs
        code = script(t"{'a(<b'}", **attributes).to_html()
        assert code.endswith(f">{content}</script>")


def test_attributes_with_javascript() -> None:
    name = "'); alert(1); ('"
    text = "\\u0027\\u0029\\u003b alert\\u00281\\u0029\\u003b \\u0028\\u0027"
    code = f"f('{text}')"
    template = t"f('{name}')"
    assert button(on_click=template).to_html() == f'<button onclick="{code}"></button>'
    for attrs in (
        {"on_click": [template]},
        {"hx_on_click": template},
        {"hx_on": {"click": template}},
        {"x_show": template},
        {"attrs": {"@click": template}},
        {"attrs": {":title": template}},
        {"dataset": {"hx-on:click": template}},
    ):
        assert code in anydiv(**attrs).to_html(), attrs


@pytest.mark.parametrize(
    "name",
    [
        *("onclick", "hx-on:click", "x-data", "x-bind", "x-text", "@click", ":style"),
        *("hx-vals", "hx-headers", "hx-get", "hx-confirm", "style", "class", "srcdoc"),
        *("href", "src", "type", "data-on:click", "_"),
    ],
)
def test_none_leaves_the_attribute_out(name: str) -> None:
    for attrs in ({name: None}, {"attrs": {name: None}}, {"dataset": {name: None}}):
        assert anydiv(**attrs, id="a").to_html() == '<div id="a"></div>'
    assert anydiv(x_bind={name: None}).to_html() == '<div x-bind="{}"></div>'


def test_list_is_written_as_json_like_a_dictionary() -> None:
    value = [1, "b'", None, {"a": True}, t"{'c'}"]
    data = [1, "b'", None, {"a": True}, "c"]
    for attrs in (
        {"x_data": value},
        {"x_data": t"{value}"},
        {":items": value},
        {"hx_vals": value},
        {"dataset": {"hx-vals": value}},
    ):
        html = anydiv(**attrs).to_html()
        text = html.partition('="')[2].partition('">')[0].replace("&quot;", '"')
        assert json.loads(text) == data, attrs
    assert anydiv(x_data=[]).to_html() == '<div x-data="[]"></div>'


class Settings(Mapping[str, Any]):
    """A mapping that is not a dictionary, such as the parameters of a request."""

    def __init__(self, **data: Any) -> None:
        self.data = data

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self.data)

    def __len__(self) -> int:
        return len(self.data)

    def __str__(self) -> str:
        return "&".join(f"{key}={value}" for key, value in self.data.items())


def test_objects_are_data_and_not_code() -> None:
    values = [
        *(Settings(location="name"), date(2026, 1, 2), Decimal("1.5"), 5, (1, "a")),
        *(UUID(int=1), b("a"), PurePosixPath("/a"), True),
    ]
    for name in ("x-data", "x-show", "@click", "onclick", "x-init", "hx-on:click"):
        for value in values:
            attrs = anydiv(attrs={name: value}).aliased_attrs
            assert attrs == anydiv(attrs={name: t"{value}"}).aliased_attrs, value
            assert json.loads(attrs[name]) is not None
    assert anydiv(on_click=[Settings(a="b"), "c"]).aliased_attrs == {
        "onclick": '{"a": "b"}\nc'
    }
    assert anydiv(hx_vals=Settings(a="b"), style=Settings(top="a;b")).aliased_attrs == {
        "hx-vals": '{"a": "b"}',
        "style": "top:a\\3b b",
    }
    # Elsewhere, the object has a text
    assert anydiv(title=Settings(a="b")).aliased_attrs == {"title": "a=b"}
    assert anydiv(x_show=True, x_cloak=True).to_html() == (
        '<div x-show="true" x-cloak="x-cloak"></div>'
    )
    with pytest.raises(TypeError, match="Plain cannot be written in JavaScript"):
        anydiv(x_data=Plain()).to_html()


def test_objects_in_json() -> None:
    values = {"price": Decimal("9.90"), "on": date(2026, 1, 2), "id": UUID(int=1), 1: 2}
    data = {"price": 9.9, "on": "2026-01-02", "id": str(UUID(int=1)), "1": 2}
    for value in (values, t"{values}"):
        assert json.loads(anydiv(hx_vals=value).aliased_attrs["hx-vals"]) == data


def test_alpine_does_not_run_texts_of_data() -> None:
    """It runs a text with these two names, also in the last versions."""
    code = JavaScript("() => 1")
    settings: Any = {"a": 1, "init": "alert(1)", "destroy": 5}
    value: Any
    for value in (
        *(settings, Settings(**settings), t"{settings}", t"{{...{settings}}}"),
        *(t"{{b: {{}}, ...{settings}}}", t"dd({settings})"),
    ):
        text = anydiv(x_data=value).aliased_attrs["x-data"]
        assert "alert" not in text
        assert '{"a": 1}' in text
    # Deeper, they have no meaning
    for value in (
        {"form": settings},
        t"{{form: {settings}}}",
        t"{{'a-b': {settings}}}",
    ):
        assert "alert" in anydiv(x_data=value).aliased_attrs["x-data"]
    assert anydiv(x_data={"init": code, "b": 1}).aliased_attrs == {
        "x-data": '{"init": () => 1, "b": 1}'
    }
    x = "alert(1)"
    for value, expected in (
        (t"{{a: 1, init: {x}}}", "{a: 1, init: null}"),
        (t"{{'destroy' : {x:>9}}}", "{'destroy' : null}"),
        (t"{{init: '{x}'}}", "{init: ''}"),
        (t'{{init: `f("{x}")`}}', '{init: `f("")`}'),
        (t"{{init: {JavaScript('f')}, a: {'b'}}}", '{init: f, a: "b"}'),
        (t"{{init() {{ f({'a'}) }}}}", '{init() { f("a") }}'),
    ):
        assert anydiv(x_data=value).aliased_attrs["x-data"] == expected


def test_alpine_does_not_run_texts_of_its_data_in_a_script() -> None:
    settings = {"a": 1, "init": "alert(1)", "b": {"init": "x"}}
    result = '{"a": 1, "b": {"init": "x"}}'
    start = "Alpine.data('p', () => ("
    assert script(t"{JavaScript(start)}{settings}))").to_html() == (
        f"<script>{start}{result}))</script>"
    )
    text = script(start, t"{{ open: 1, ...{settings} }}))").to_html()
    assert f"...{result}" in text
    assert "alert" in script(start, t"{{ form: {settings} }}))").to_html()
    assert "alert" in script(t"Alpine.store('p', {settings})").to_html()


def test_dictionary_in_x_bind_has_attributes() -> None:
    name = "'+f()+'"
    attrs = {
        "@click": t"save({name})",
        "x-show": "open",
        ":class": {"a": JavaScript("open")},
        "x-text": t"{name}",
        "x-data": {"init": "f()"},
        "x-transition": True,
        "title": name,
        "disabled": True,
        "class": ["a", "b"],
        "style": {"color": "a;b"},
        "lang": None,
    }
    text = r"\u0027\u002bf\u0028\u0029\u002b\u0027"
    expected = {
        "@click": f'save("{text}")',
        "x-show": "open",
        ":class": '{"a": open}',
        "x-text": f'"{text}"',
        "x-data": "{}",
        "x-transition": True,
        # Older versions of Alpine.js run these
        "x-bind:title": f'"{text}"',
        "x-bind:disabled": "true",
        "x-bind:class": '"a b"',
        "x-bind:style": r'"color\u003aa\u005c3b b"',
    }
    for value in (attrs, Settings(**attrs), t"{attrs}"):
        code = anydiv(x_bind=value).aliased_attrs["x-bind"]
        assert json.loads(code) == expected
    code = t"{{'@click': {name}, 'x-text': 'f(\"{name}\")', a: {name}}}"
    literal = format_js(t"{f'"{text}"'}")  # The code is a text, in which this is a text
    assert anydiv(x_bind=code).aliased_attrs["x-bind"] == (
        f"{{'@click': {literal}, 'x-text': 'f(\"\")', a: \"{text}\"}}"
    )


def test_list_in_an_event_has_code() -> None:
    code = ["a();", t"b({'c'});"]
    for name in ("on_click", "hx_on_click", "@click", "x-on:click", "x-init"):
        html = anydiv(**{name: code}).to_html()
        assert '="a();\nb(&quot;c&quot;);"' in html


def test_pieces_of_code_in_an_event_are_on_their_own_lines() -> None:
    """Without a semicolon, a space would make one statement of them."""

    def join(*pieces: Any, name: str = "onclick") -> str:
        code: str = anydiv(attrs={name: [*pieces]}).aliased_attrs[name]
        return code

    assert join("save()", None, t"close({'a'})") == 'save()\nclose("a")'
    # The line break ends the comment, so the quote after it is a real one
    assert join("a() // it's", t"b('{"c'd"}', {'e'})") == (
        "a() // it's\nb('c\\u0027d', \"e\")"
    )
    # In a text, it would be an error or change the text
    for start in ("a('", 'a("', "a(`", "a(/", "a(/[", "/* a"):
        assert join(start, t"{'b'}") == f"{start} b"
    # In htmx 1, a line can start another event
    assert join("click: a();", "b()", name="hx-on") == "click: a(); b()"


def test_javascript_takes_the_same_as_an_event() -> None:
    values: Any = [
        *("save()", "", JavaScript("a()"), t"save({'a'})", {"a": "b'"}, 5, date.min),
        *([t"save({'a'})", None, "b()"], ["a() // it's", t"{'b'}"], ("a", 1), True),
    ]
    for value in values:
        code = JavaScript(value)
        assert type(code) is JavaScript
        assert code == anydiv(on_click=value).aliased_attrs.get("onclick", "")
    assert JavaScript() == JavaScript(None) == Safe(None) == ""


def test_attributes_with_json() -> None:
    name = 'x", "admin": "1'
    for attrs in (
        {"hx_vals": t'{{"name": "{name}"}}'},
        {"hx_vals": t'{{"name": {name}}}'},
        {"hx_vals": t"{ {'name': name} }"},
        {"hx_vals": {"name": name}},
        {"hx_headers": t'{{"name": {name}}}'},
        {"x_data": {"name": name}},
        {"x_data": t"{ {'name': name} }"},
    ):
        html = anydiv(**attrs).to_html()
        text = html.partition('="')[2].partition('">')[0].replace("&quot;", '"')
        assert json.loads(text) == {"name": name}, attrs


def test_compiled_functions_have_the_same_code() -> None:
    def get_element(x: Any) -> div:
        return div(
            script(x),
            script(t"let a = {x}"),
            button("a", on_click=t"f({x})"),
            p(style=cast(Any, {"color": x})),
            id="a",
        )

    for x in ("a", "';alert(1)", t"'{'1;'}'", [t"{'a'}"]):
        assert compiled(get_element)(x).to_html() == get_element(x).to_html()


# CSS


def write_color(value: Any) -> list[str]:
    """Get how the value of a color is written in all the places that take it."""
    attrs: list[Any] = [{"color": value}, t"color:{value}", {"color": t"{value}"}]
    rules = [
        format_styles(cast(Any, {"p": {"color": value}})),
        format_css(t"p {{ color: {value}; }}"),
    ]
    return [
        *(rule.removeprefix("p { color: ").removesuffix("; }") for rule in rules),
        *(div(style=style).aliased_attrs["style"][len("color:") :] for style in attrs),
    ]


@pytest.mark.parametrize(
    "value",
    [
        *("red;position:fixed", "red} body{display:none", "url(x", 'url("a', "a{}"),
        *(
            "'",
            '"',
            "/*",
            "/* a *",
            "/*/",
            "*/",
            "/* a */ b;c",
            "/* a */ /",
            "red\\",
            "a)",
            "(a",
            "a]",
            "a\n'b",
        ),
        *("u\\72l(x;y:z)", "\\75 rl('x)", "</*;position:fixed;x:*/", "<b>", "1/"),
        *("url(a'b)", "url(a b)", "url(a/*b)", "<url(a'b)", "([)]", "\0url({b)"),
        "&url([)",
        *('url(\xa0"a);b:")', "url(\v'a);b:')", "url(\x85'a)')", "url(\u3000'a)')"),
        *("url(\u2028'a);b:')", "×url(a)", "·url('a')", "éURL(a", "a;\xa0", "a;\v"),
    ],
)
def test_text_that_is_not_one_css_value_is_escaped(value: str) -> None:
    for text in write_color(value):
        assert CSS_TEXT.fullmatch(text), text
        assert read_css(text) == value


@pytest.mark.parametrize(
    "value",
    [
        *("red", "#fff", "1px solid rgb(0 0 0 / 50%)", "calc((1px + 2px) * 3)", ""),
        *('url("a;b.png") no-repeat', "url(/a/b.png?x=1)", "url( a.png )"),
        *("url(data:image/png;base64,AAAA==)", "'Open Sans', serif", '"\\201C" "}"'),
        *("var(--a, #fff) !important", "[start] 1fr [end]", "'</b>'", "'it\\'s'"),
    ],
)
def test_usual_css_values_stay_the_same(value: str) -> None:
    # Ludic writes "</" in this way in a whole style sheet, see ``escape_css``
    assert {*write_color(value)} <= {value, value.replace("</", "<\\/")}


@pytest.mark.parametrize(
    "value",
    [
        *("red /* brand */", "/* a */ red", "red/* ; } ' \" ( */", "/**/", "/***/ 1px"),
        "url(a.png) /* url(b */ no-repeat",
    ],
)
def test_closed_comment_stays_in_css(value: str) -> None:
    assert {*write_color(value)} == {value}


def test_semicolon_at_the_end_of_a_css_value_is_left_out() -> None:
    for value in ("red;", "red ; ", "red;;\n"):
        styles: Any = {"color": value, "top": 0}
        assert div(style=styles).to_html() == '<div style="color:red;top:0"></div>'
        assert format_styles({"p": styles}) == "p { color: red; top: 0; }"
    for value in ("a:b;c;", "'a;", "(a;", "a\\;"):
        text = (
            anydiv(style={"color": value}).aliased_attrs["style"].removeprefix("color:")
        )
        assert read_css(text) == value


def test_custom_property_can_have_blocks() -> None:
    styles = {"p": {"--a": "{ b: 1; c: {} }", "--b": "{", "color": "{}"}}
    assert format_styles(cast(Any, styles)) == (
        "p { --a: { b: 1; c: {} }; --b: \\7b ; color: \\7b \\7d ; }"
    )


@pytest.mark.parametrize(
    "selector",
    [
        *(".md\\:flex", ".\\32 xl", "a > b", "a:not(.b, [href='x'])", "a_b", "&:hover"),
        *("&#main", "&.b", "& > b"),
        *("@media (width >= 10px)", "@media (width < 10px)", ".w-1\\/2"),
    ],
)
def test_usual_selectors_stay_the_same(selector: str) -> None:
    assert selector in style({selector: {"color": "red"}}).to_html()


def test_tstring_is_a_name_in_css() -> None:
    names = {t"--{'a:b;c'}": "red", t"--{'gap'}": 1, "top": 0}
    assert anydiv(style=names).aliased_attrs == {
        "style": "--a\\3a b\\3b c:red;--gap:1;top:0"
    }
    styles: Any = {
        t"#card-{5}": {t"--{'a'}": "{}"},
        (t".{'a b'}", "p"): {"top": 0},
        t"@media (min-width: {1.5}em)": {"p": {"top": 1}},
    }
    assert format_styles(styles) == (
        "#card-5 { --a: {}; }\n.a\\20 b { top: 0; }\np { top: 0; }\n"
        "@media (min-width: 1.5em) { p { top: 1; } }"
    )


def test_value_next_to_a_name_in_css_is_a_part_of_it() -> None:
    x = "x,b"
    for template, expected in (
        (t".user-{x} {{}}", ".user-x\\2c b {}"),
        (t".{x} #{x} --{x} é{x}", ".x\\2c b #x\\2c b --x\\2c b éx\\2c b"),
        (t"{x}-a {x}é {x}{'b'} {x}", "x\\2c b-a x\\2c bé x\\2c bb x,b"),
        (t".a\\:{x} .\\31 {x}", ".a\\:x\\2c b .\\31 x\\2c b"),
        (t"a, {x} > b", "a, x,b > b"),
        (t".{'a.b'} .a{'.b'}", ".a\\2e b .a\\2e b"),
        # Numbers, colors and the start of a name
        (t"a: {'1.5'}px -{'.5'}em 5{'%'} {'-1'}px", "a: 1.5px -.5em 5% -1px"),
        (t"{'.card'}__title {{ a: {'#fff'}8 }}", ".card__title { a: #fff8 }"),
    ):
        assert format_css(template) == expected


@pytest.mark.parametrize(
    "value", ["a,b", "a, b", "a,", "&", "a{", "(", "'", "a\\", ":b"]
)
def test_value_in_a_nested_selector_is_a_part_of_the_name(value: str) -> None:
    name = re.sub(r"[^\w-]", lambda char: f"\\{ord(char[0]):x} ", value)
    rule = {"top": 0}
    styles: Any = {
        t".u-{value}": {
            t"&-{value}": {t"&{value}, .c": rule},
            t"[title='{value}'] &": rule,
            "&b": rule,
        }
    }
    parent = f".u-{name}"
    assert format_styles(styles).splitlines() == [
        f"{parent}-{name}{name}, {parent}-{name} .c {{ top: 0; }}",
        f"[title='{name}'] {parent} {{ top: 0; }}",
        f"{parent}b {{ top: 0; }}",
    ]


@pytest.mark.parametrize(
    "selector", ["url(a{b)", "&url(a{b)", "&rl(x'a)')", "&(x'a)')", "(a)", "a(b)"]
)
def test_brackets_get_no_other_name_in_a_nested_selector(selector: str) -> None:
    for key in (selector, t"{selector}", t"&{selector}"):
        styles: Any = {"u": {key: {"url&": {"top": 0}}}}
        assert not re.search(r"(?<!\\)[({'].*top", format_styles(styles)[:-12])
        assert "\\28 " in format_styles(styles)


@pytest.mark.parametrize(
    ("parent", "selector"),
    [
        ("*", "/&"),
        ("*, x", "/&'*/{}body{}'"),
        ("x,a\\ ", "&'{} body{} '"),
        (".a, /", "&* b"),
    ],
)
def test_nested_selector_is_only_a_selector(parent: str, selector: str) -> None:
    rule = {"top": 0}
    for styles in (
        {parent: {selector: rule}},
        {parent: {t"{Safe(selector)}": rule}},
        {parent: {"&": {selector: rule}}},
        {parent: {"@media print": {selector: rule}}},
    ):
        css = format_styles(cast(Any, {**cast(Any, styles), "#end": rule}))
        css = re.sub(r"\\[0-9a-f]{1,6} |\\.|'[^']*'", "_", css)
        assert "/*" not in css
        assert "'" not in css
        assert css.endswith("#end { top: 0; }")


def test_safe_selector_stays_as_it_is() -> None:
    styles: Any = {".a": {Safe("&[b"): {Safe("c]"): {"top": 0}}}}
    assert format_styles(styles) == ".a[b c] { top: 0; }"


def test_brackets_of_a_pseudo_class_stay() -> None:
    styles: Any = {t"a:{'not(.b)'}": {t":{'is(p, b)'} i:not(&)": {"top": 0}}}
    assert format_styles(styles) == ":is(p, b) i:not(a:not(.b)) { top: 0; }"


def test_names_in_css_stay_names() -> None:
    assert format_styles(cast(Any, {"&quot": {"</*": "b"}})) == (
        "\\26 quot { \\3c \\2f \\2a : b; }"
    )
    styles = {"p{} b": {"color": "red"}, "p": {"a: b; c": "d"}}
    assert format_styles(cast(Any, styles)) == (
        "p\\7b \\7d \\20 b { color: red; }\np { a\\3a \\20 b\\3b \\20 c: d; }"
    )


def test_css_value_has_no_other_meaning_with_the_text_around() -> None:
    assert format_css(t"a: 1 /{'*;'}") == "a: 1 /\\2a \\3b "
    assert format_css(t"a: 1 /{'2'}") == "a: 1 /2"
    assert format_css(t"a: calc({'1/'}*2)") == "a: calc(1\\2f *2)"
    assert format_css(t"a: ur{"l(a'b)"}") == "a: url\\28 a\\27 b\\29 "
    assert format_css(t"a: {'ur'}{"l(a'b)"}") == "a: url\\28 a\\27 b\\29 "
    assert format_css(t"a: {'url'}(b{';'}c)") == "a: url(b\\3b c)"
    assert format_css(t"a: #{'url(b{)'}") == "a: #url\\28 b\\7b \\29 "
    assert format_css(t"a: \\a {'url(b{)'}") == "a: \\a url\\28 b\\7b \\29 "
    assert format_css(t"a: {';'}{'url(b{)'}") == "a: \\3b url\\28 b\\7b \\29 "
    assert format_css(t"/* a */{'*'}; b: {'c'}") == "/* a */*; b: c"
    assert format_css(t"a: {'1px'}{'2'}, {'rgb(0 0 0)'}") == "a: 1px2, rgb(0 0 0)"
    # A value is not a property and not a rule
    assert format_css(t"a: b; {'c: d'}") == "a: b; c\\3a \\20 d"
    assert format_css(t"{'@import "a"'}") == "\\40 import\\20 \\22 a\\22 "


@pytest.mark.parametrize(
    ("before", "after"),
    [
        *(("a: '", "'"), ('a: "', '"'), ("a: 'it\\'s ", "'"), ("/* ", " */")),
        *(("/* it's */ a: '", "'"), ("a: url(", ")"), ("a: URL( ", " )")),
        *(("a: '\n; b: '", "'"), (".a\\' { b: '", "'"), ("a: url('b'); c: '", "'")),
    ],
)
def test_value_in_a_text_of_css(before: str, after: str) -> None:
    for value in get_texts():
        template = Template(before, Interpolation(value, "value", None, ""), after)
        text = split(template, format_css)
        assert CSS_TEXT.fullmatch(text), text
        assert read_css(text) == value


def test_safe_css_is_written_as_it_is() -> None:
    assert {*write_color(Safe("red; top: 0"))} == {"red; top: 0"}


def test_ampersand_in_css_is_not_an_entity_in_svg() -> None:
    html = svg(style(t"a {{ b: {'url("?a&quot;b")'} }}")).to_html()
    assert '"?a\\26 quot;b"' in html


# HTML in srcdoc


def test_srcdoc() -> None:
    text = "<img src=x> & 'a'"
    escaped = "&#60;img&#32;src&#61;x&#62;&#32;&#38;&#32;&#39;a&#39;"
    template = (
        t"<b title='{text}'>{text}</b>{p('<', b(1))}{[t'<i>{text}</i>', 1]}{None}"
    )
    element = iframe(srcdoc=template)
    assert element.aliased_attrs["srcdoc"] == (
        f"<b title='{escaped}'>{escaped}</b><p>&lt;<b>1</b></p><i>{escaped}</i>1"
    )
    assert iframe(srcdoc=t"{text!r:.2}{Safe('<hr>')}").aliased_attrs["srcdoc"] == (
        "&#34;&#60;<hr>"
    )
    assert element.to_html().count("<") == 2


# Addresses


@pytest.mark.parametrize(
    "url",
    [
        *("javascript:go()", "JavaScript:go()", " \x01javascript:go()"),
        *("java\nscript\t:go()", "javascript:void(0);go()", "javascript:;go()"),
        "js:go()",  # For a button in a form with "hx-boost"
    ],
)
def test_script_in_an_address_does_not_run(url: str) -> None:
    @compiled
    def link(x: Any) -> a:
        return a("a", href=x)

    anya: Any = a
    for element in (
        *(a("a", href=url), a("a", href=t"{url}"), a("a", attrs={"href": url})),
        *(a("a", attrs={"HREF": url}), a("a", attrs={"xlink:href": url}), link(url)),
        *(anya("a", href=url, foo="x"), anya("a", href=Safe(url)), Link("a", to=url)),
        *(form(action=url), button(formaction=url), iframe(src=url), embed(src=url)),
        *(object(data=url), iframe(srcdoc=t"<a href='{url}'>a</a>")),
        iframe(srcdoc=t"<a HREF = {''}{url}>a</a>"),
    ):
        # In srcdoc, the HTML inside has entities too
        assert "unsafe:" in unescape(unescape(element.to_html())), element


def test_first_characters_of_a_script_in_an_address() -> None:
    """Only addresses that start with them are checked as a whole."""
    urls = ("javascript:go()", "avascript:go()", "s:go()")
    refused = {
        char
        for char in map(chr, range(sys.maxunicode + 1))
        if any(is_script_url(f"{char}{url}") for url in urls)
    }
    assert refused == SCRIPT_URL_START
    assert not is_script_url("")


def test_first_character_does_not_change_the_check_of_an_address() -> None:
    @compiled
    def link(x: Any) -> a:
        return a("a", href=x)

    anya: Any = a
    starts = [
        "",
        *map(chr, range(0x250)),
        *"\u2028\u3000\ufeff\uff4a\U0001d423\U0010ffff",
    ]
    starts += [
        "&#106;",
        "&#x6A;",
        "&Tab;",
        "&#1;",
        "&nbsp;",
        "\t\xa0",
        "\xa0\t",
        "\0 J",
    ]
    for start in starts:
        for url in ("javascript:go()", "avascript:go()", "s:go()", "", ":"):
            text = f"{start}{url}"
            expected = format_url(text, escape(text, quote=False)).replace(
                '"', "&quot;"
            )
            # An empty value leaves the attribute out
            html = f'<a href="{expected}">a</a>' if text else "<a>a</a>"
            assert a("a", href=text).to_html() == html
            assert link(text).to_html() == html
            assert anya("a", href=text, foo="").to_html() == html
            assert a("a", attrs={"href": text}).to_html() == html
            assert a("a", href=t"{text}").to_html() == html


def test_script_in_an_address_of_alpine_does_not_run() -> None:
    value: Any
    url = "javascript:go()"
    text = r"unsafe\u003ajavascript\u003ago\u0028\u0029"
    for value in (t"{url}", t"'{url}'", t"open ? {url} : ''", t"{t'{url}'}"):
        for name in (":href", "x-bind:src", "x-bind:formaction.camel", ":HREF"):
            attrs = anydiv(attrs={name: value}).aliased_attrs
            assert text in attrs[name]
    for value in ({"href": url}, {":src": t"{url}"}, t"{{src: {url}}}"):
        assert "unsafe" in anydiv(x_bind=value).to_html()
    for value in (t"{'/a:b'}", t"{JavaScript('link')}", t"'/a?b={url}'", t"{None}"):
        assert "unsafe" not in anydiv(attrs={":href": value}).to_html()
    assert "unsafe" not in anydiv(attrs={":title": t"{url}"}).to_html()


def test_value_cannot_start_code_in_htmx() -> None:
    """In version 4, ``hx-confirm`` and addresses that start with js: run."""

    class Text:
        def __str__(self) -> str:
            return "js:go()"

    for name in ("hx_confirm", "hx_get", "hx_action", "data-hx-post", "hx-query"):
        for value in ("js:go()", " JavaScript:go()", Safe("js&#58;go()")):
            for template in (t"{value}", t"{''}{value}", t"{value[:1]}{value[1:]}"):
                html = anydiv(attrs={name.replace("_", "-"): template}).to_html()
                if value != "js&#58;go()" or template.strings == ("", ""):
                    assert '="unsafe:' in html, html
        assert '="unsafe:js:go()"' in anydiv(**{name: Text()}).to_html()
        for text in (t"Delete {'js:go()'}?", t"/a/{'js:'}", "js:go()", t"{'/a'}"):
            assert "unsafe" not in anydiv(**{name: text}).to_html()
    # The developer can write code, in which a value is data
    assert anydiv(hx_confirm=t"js:ask({'a b'}, '{"'"}')").aliased_attrs == {
        "hx-confirm": "js:ask(\"a b\", '\\u0027')"
    }
    code = JavaScript("js:go()")
    assert anydiv(hx_confirm=t"{code}").aliased_attrs == {"hx-confirm": "js:go()"}


def test_entity_in_a_safe_address() -> None:
    url: Any = Safe("java&#115;cript&colon;go()")
    assert a("a", href=url).to_html().startswith('<a href="unsafe:java&#115;')
    # In a text, they are no entities
    assert a("a", href=str(url)).to_html() == (
        '<a href="java&amp;#115;cript&amp;colon;go()">a</a>'
    )


@pytest.mark.parametrize(
    "url",
    [
        *("/a:b", "https://a.b/javascript:x", "mailto:a@b.c", "javascript:void(0)"),
        *("javascript:;", "javascript:", "#a:b", "data:image/png;base64,AA==", "a:"),
        JavaScript("javascript:go()"),
    ],
)
def test_other_addresses_stay_the_same(url: str) -> None:
    assert a("a", href=url).to_html() == f'<a href="{url}">a</a>'
    assert a("a", attrs={"href": url}).to_html() == f'<a href="{url}">a</a>'


def test_address_in_a_text_stays_the_same() -> None:
    url = "javascript:go()"
    assert p(url, title=url).to_html() == f'<p title="{url}">{url}</p>'
    srcdoc = iframe(srcdoc=t"<p title='{url}'>{url}</p>").to_html()
    assert "unsafe:" not in srcdoc


# Patterns


@pytest.mark.parametrize("flags", [re.NOFLAG, re.IGNORECASE, re.ASCII])
@pytest.mark.parametrize(
    "more", ["-", "&", " ", ".,-", "\\&-\0", " \t\r\n\f-", "\0#@/<-"]
)
def test_set_without_ascii_characters_is_the_same(
    more: str, flags: re.RegexFlag
) -> None:
    everything = "".join(map(chr, range(sys.maxunicode + 1)))
    names, others = rf"[\w\x80-\U0010ffff{re.escape(more)}]", ascii_except(more)
    found = "".join(re.findall(names, everything, flags))
    assert "".join(re.findall(f"[^{others}]", everything, flags)) == found
    rest = "".join(re.findall(f"[{others}]", everything, flags))
    assert len(rest) + len(found) == len(everything)


PATTERNS = r"""
import re
found, compile = [], re.compile
def remember(pattern, flags=0):
    found.append(ascii(pattern))
    return compile(pattern, flags)
re.compile = remember
import ludic.catalog, ludic.html
assert len(found) > 50
print(*{x for x in found if "U0010ffff" in x}, sep="\n")
"""


def test_import_compiles_no_large_sets() -> None:
    """Such a range costs as much time as twenty other patterns, see ascii_except."""
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", PATTERNS], check=True, capture_output=True, text=True
    )
    assert result.stdout.strip() == ""


# Other places


def test_tstring_marked_as_safe_or_as_javascript() -> None:
    with pytest.raises(TypeError, match="Pass the t-string itself"):
        Safe(t"<b>{'x'}</b>")
    # A component can mark code from its caller, which is a text or a t-string
    code = JavaScript(t"save({'alert(1)'})")
    assert type(code) is JavaScript
    assert code == 'save("alert\\u00281\\u0029")'
    assert anydiv(on_click=t"track(); {code}").aliased_attrs["onclick"] == (
        f"track(); {code}"
    )


def test_tstring_with_a_text_stays_the_same() -> None:
    element = a("b", href=t"/{'a b'}?c={1}", title=t"{'<'}", x_ref=t"{'a.b'}")  # type: ignore[call-arg]
    assert element.to_html() == ('<a href="/a b?c=1" title="&lt;" x-ref="a.b">b</a>')
