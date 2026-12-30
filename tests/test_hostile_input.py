"""Texts of users must never change the structure of a page.

Every place that takes a value is rendered twice, with a harmless word and with hostile
texts. Both pages are parsed and must have the same elements and attributes, in which
only the word is replaced.
"""

import inspect
import random
import re
from collections.abc import Callable, Iterator
from functools import partial
from html.parser import HTMLParser
from typing import Annotated, Any, cast

import pytest

from ludic import compiled, html
from ludic.attrs import Attrs, GlobalAttrs
from ludic.base import BaseElement
from ludic.catalog import (
    buttons,
    cards,
    forms,
    headers,
    icons,
    items,
    layouts,
    lists,
    loaders,
    messages,
    navigation,
    pages,
    quotes,
    tables,
    tabs,
    typography,
)
from ludic.components import Block, Inline
from ludic.elements import Blank
from ludic.format import escape_css
from ludic.html import a, div, iframe, input, p, td, tr
from ludic.styles.themes import Fonts, LightTheme
from ludic.types import Safe
from ludic.utils import get_element_attrs_annotations

# Without types, because users can send anything
anything: Any = html
anyfield: Any = forms.InputField

WORD = "Word"
SCRIPT = "<script>alert(1)</script>"
TEXTS = [
    f'">{SCRIPT}',
    f"'>{SCRIPT}",
    '" onclick="alert(1)" x=\'',
    "' onclick=alert(1) x=",
    " onclick=alert(1) ",
    f"</style></script></title></textarea>{SCRIPT}",
    f"--><!--{SCRIPT}]]>",
    "&quot;&gt;&lt;script&gt; &#34; &amp;quot; &",
    "{1:id} {0} %s {x!r}",
    "/><img src=x onerror=alert(1)>\n<b",
]


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: list[Any] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        self.events.append((tag, *attrs))

    def handle_endtag(self, tag: str) -> None:
        self.events.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if self.events and isinstance(self.events[-1], list):
            self.events[-1][0] += data
        else:
            self.events.append([data])

    def handle_comment(self, data: str) -> None:
        self.events.append(("<!--", data))

    def handle_decl(self, decl: str) -> None:
        self.events.append(("<!", decl))

    def unknown_decl(self, data: str) -> None:
        self.events.append(("<![", data))


def parse(page: str) -> list[Any]:
    parser = _Parser()
    parser.feed(page)
    parser.close()
    return parser.events


def replace(value: Any, text: str) -> Any:
    if isinstance(value, str):
        return value.replace(WORD, text)
    if isinstance(value, list | tuple):
        return type(value)(replace(item, text) for item in value)
    return value


def get_structure(events: list[Any]) -> list[Any]:
    """Get the tags with the names of attributes, for texts that are changed."""
    return [
        (event[0], *(name for name, _ in event[1:]))
        if isinstance(event, tuple)
        else event
        for event in events
        if not isinstance(event, list)
    ]


def check(render: Callable[[str], Any], text: str, exact: bool = True) -> None:
    def get_html(value: str) -> str:
        result = render(value)
        return result.to_html() if isinstance(result, BaseElement) else str(result)

    expected, found = parse(get_html(WORD)), parse(get_html(text))
    if exact:
        assert found == replace(expected, text)
    else:
        assert get_structure(found) == get_structure(expected)


ELEMENTS = [
    cls
    for _, cls in inspect.getmembers(html, inspect.isclass)
    if issubclass(cls, BaseElement)
    and cls.html_name
    and cls.__module__ in ("ludic.html", "ludic.svg")
]
# Their values are not texts, see the other tests
_OTHERS = {"attrs", "dataset", "style", "classes"}


@pytest.mark.parametrize("cls", ELEMENTS, ids=lambda cls: cls.__name__)
def test_attributes_of_elements(cls: Any) -> None:
    children: tuple[Any, ...] = ({},) if cls is html.style else ()

    def check_name(name: str, text: str) -> None:
        check(lambda x: cls(*children, **{name: x}), text)
        check(lambda x: cls(*children, **{name: f"a{x}"}), text)

    for name in {*get_element_attrs_annotations(cls), *GlobalAttrs.__annotations__}:
        if name not in _OTHERS:
            for text in TEXTS:
                check_name(name, text)


@pytest.mark.parametrize("cls", ELEMENTS, ids=lambda cls: cls.__name__)
def test_children_of_elements(cls: Any) -> None:
    if cls.void_element or cls is html.style:
        return
    # Browsers do not decode entities there, so only the structure is the same.
    exact = cls not in (html.script, html.iframe)
    for text in TEXTS:
        check(lambda x: cls(x), text, exact)
        check(lambda x: cls("a", x, 1, x), text, exact)
        check(lambda x: cls([x, (x,)], (i for i in [x])), text, exact)
        check(lambda x: cls(t"a {x} b"), text, exact)


def _create(cls: Any, x: str) -> Any:
    return cls(x, id=x, title=x, class_=x)


def _get_places() -> Iterator[tuple[str, Callable[[str], Any]]]:
    """Get the places where the text has to stay as it is."""
    yield "str()", lambda x: str(p(x, title=x))
    yield "__html__", lambda x: p(x, title=x).__html__()
    yield "_repr_html_", lambda x: p(x, title=x)._repr_html_()
    yield "bytes()", lambda x: bytes(p(x, title=x)).decode()
    yield "to_string", lambda x: div(p(x, title=x), x).to_string()
    yield "repr()", lambda x: repr(div(p(x, title=x), x))
    yield "Blank", lambda x: Blank(x, t"{x}", [x])
    yield "Block", lambda x: Block(x, t"{x}", id=x)
    yield "Inline", lambda x: Inline(x, t"{x}", id=x)

    yield "nested t-string", lambda x: p(t"a {t'{x} {p(t"{x}")}'}")
    yield "t-string with !s", lambda x: p(t"{x!s}")
    yield "t-string with a spec", lambda x: p(t"{x:<1}")
    yield "t-string with a list", lambda x: p(t"{[x, p(x)]}")
    yield "t-string attribute", lambda x: a(href=t"/{x}", title=t"{x!s} {t'{x}'}")

    yield "attrs", lambda x: anything.div(attrs={"a": x, "b": [x], "d_": t"{x}"})
    yield "dataset", lambda x: anything.div(dataset={"a": x, "b": [x], "c": t"{x}"})
    yield "attribute given twice", lambda x: anything.div(class_=x, classes=[x, t"{x}"])
    yield "unknown attribute", lambda x: anything.div(any_thing=x)
    yield "value of input", lambda x: anything.input(type=x, value=x)
    yield "srcdoc", lambda x: iframe(srcdoc=x)

    components: list[Any] = [
        *(buttons.Button, buttons.ButtonPrimary, items.Key),
        *(items.Value, layouts.Box, layouts.Stack, lists.Item, lists.List),
        *(lists.NumberedList, messages.Message, messages.Title, forms.Option),
        *(tables.TableHead, tables.TableRow, typography.Paragraph, typography.Code),
        *(typography.CodeBlock, layouts.Center, layouts.Cluster, layouts.Cover),
        *(layouts.Grid, layouts.Switcher, layouts.Frame),
    ]
    for cls in components:
        yield cls.__name__, partial(_create, cls)
    yield "Anchor", lambda x: headers.Anchor(x, target=x)
    yield "ButtonLink", lambda x: buttons.ButtonLink(x, to=x, classes=[x])
    yield "Hero", lambda x: layouts.Hero(x, side=x, title=x)
    yield (
        "Item with a side",
        # The class of the row says if this is only a word or two
        lambda x: lists.Item(x, note=x, side=f"A text that is long {x}", title=x),
    )
    yield "Card", lambda x: cards.Card(x, to=x, title=x)
    yield (
        "CodeBlock",
        lambda x: typography.CodeBlock(
            f"a{x}", label=x, copy_button=True, remove_whitespaces=False
        ),
    )
    yield "Icon", lambda x: icons.WithIcon(icons.Icon(src=x, alt=x), x)
    yield "LazyLoader", lambda x: loaders.LazyLoader(load_url=x, placeholder=x)
    yield "Link", lambda x: typography.Link(x, to=x)
    yield "Loading", lambda x: loaders.Loading(id=x)
    yield (
        "Navigation",
        lambda x: navigation.Navigation(
            navigation.NavItem(x, to=x, active=True, id=x, classes=[x]),
            navigation.NavSection(navigation.NavHeader(x, id=x), title=x),
            aria_label=x,
        ),
    )
    yield (
        "Pagination",
        lambda x: navigation.Pagination(
            page=2, pages=9, url="/", previous=x, next=x, aria_label=x
        ),
    )
    yield "NavBar", lambda x: navigation.NavBar(x, id=x)
    yield "Quote", lambda x: quotes.Quote("Text ", x, source_url=x, source_text=x)
    yield "Tabs", lambda x: tabs.Tabs(tabs.Tab(x, label=x, id=x), name=x, id=x)
    yield (
        "TableOfContents",
        lambda x: navigation.TableOfContents(
            html.h2(x, id=x), headers.H2(x, id=x), label=x
        ),
    )
    yield (
        "Table",
        lambda x: tables.Table(
            tables.TableHead(x, id=x),
            tables.TableRow(x, td(x), title=x),
            id=x,
            head_attrs={"id": x},
            body_attrs={"id": x},
        ),
    )
    yield "Pairs", lambda x: items.Pairs(items=[("a", x)], id=x)
    yield "InputField", lambda x: anyfield(name=x, value=x, label=x)
    yield "TextAreaField", lambda x: forms.TextAreaField(f"a{x}", name=x, label=x)
    yield (
        "SelectField",
        # A list, because the length of a text decides about the class of others
        lambda x: forms.SelectField(
            forms.Option(x, value=x), name=x, label=x, multiple=True
        ),
    )
    yield (
        "ChoiceField",
        lambda x: forms.ChoiceField(
            name=x, id=x, label=x, choices=[(x, x)], selected=x
        ),
    )
    yield "Form", lambda x: forms.Form(p(x), action=x)
    yield (
        "HtmlPage",
        lambda x: pages.HtmlPage(
            pages.Head(
                html.meta(name=x, content=x),
                title=x,
                favicon=x,
                charset=x,
                load_styles=False,
            ),
            pages.Body(x, pages.ColorSchemeToggle(x, title=x), htmx_path=x),
            lang=x,
        ),
    )


_PLACES = dict(_get_places())


@pytest.mark.parametrize("name", _PLACES)
def test_texts_in_other_places(name: str) -> None:
    for text in TEXTS:
        check(_PLACES[name], text)


def _create_form(kind: Any) -> Callable[[str], Any]:
    meta = forms.FieldMeta(kind=kind, attrs={"options": [{"value": "a"}]})
    if kind != "select":
        meta = forms.FieldMeta(kind=kind)
    column = tables.ColumnMeta(kind=meta)

    class Spec(Attrs):
        id: Annotated[str, tables.ColumnMeta(identifier=True)]
        name: Annotated[str, meta, column]
        text: Annotated[str, tables.ColumnMeta()]

    def create(x: str) -> Any:
        rows = [Spec(id=x, name=x, text=x)]
        return Blank(
            *forms.create_fields(cast(Any, {"name": x}), spec=Spec),
            *tables.create_rows(rows, spec=Spec),
        )

    return create


def _change_text() -> Iterator[tuple[str, Callable[[str], Any]]]:
    """Get the places that change the text, for example to lower case."""
    yield "element in attribute", lambda x: p(title=t"{p(x)}")
    yield "str(element) as child", lambda x: p(str(p(x)))
    yield "srcdoc with an element", lambda x: iframe(srcdoc=p(x))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    yield "t-string with !r", lambda x: p(t"{x!r}", title=t"{x!a} {x:_>300}")
    yield "hx_vals", lambda x: div(hx_vals={"a": x, x: [x]}, hx_headers={x: t"{x}"})
    yield "event", lambda x: div(on_click=t"f({x}, '{x}', `{x}`)")
    yield "hx_on", lambda x: anything.div(hx_on={"click": t"f({x})"})
    yield "x-data", lambda x: anything.div(x_data={"a": x, x: [x]})
    yield (
        "style with a t-string",
        lambda x: anything.div(style=t"color: {x}; top: '{x}'"),
    )
    yield (
        "style with a dictionary",
        lambda x: anything.div(style={"color": x, "--a": t"{x}"}),
    )
    yield "srcdoc with a t-string", lambda x: iframe(srcdoc=t"<b title='{x}'>{x}</b>")
    yield "script with a t-string", lambda x: html.script(t"f({x}, '{x}', /* {x} */ 1)")
    yield "script address", lambda x: a("a", href=f"javascript:{x}")
    yield "htmx_config", lambda x: pages.Head(htmx_config={x: x}, load_styles=False)
    yield "styles_url", lambda x: pages.Head(styles_url=x)
    yield "H1", lambda x: headers.H1(x, anchor=True)
    yield "H2", lambda x: headers.H2(x, anchor=True)
    yield "WithAnchor", lambda x: headers.WithAnchor(x)
    yield "keys of Pairs", lambda x: items.Pairs(items={x: x}.items())
    yield (
        "table of contents",
        lambda x: navigation.TableOfContents(headers.H2(x, anchor=True)),
    )
    yield "default name of Tabs", lambda x: tabs.Tabs(tabs.Tab(label=x))
    for kind in ("input", "textarea", "checkbox", "select"):
        yield f"fields with {kind}", _create_form(kind)


_CHANGED = dict(_change_text())


@pytest.mark.parametrize("name", _CHANGED)
def test_texts_that_are_changed(name: str) -> None:
    for text in TEXTS:
        check(_CHANGED[name], text, exact=False)


@pytest.mark.parametrize(
    "language", ["python", "html", "text", "javascript", "css", "bash", "json"]
)
def test_highlighted_code(language: str) -> None:
    for text in TEXTS:
        page = typography.CodeBlock(text, language=language).to_html()
        tags = {event[0] for event in parse(page) if isinstance(event, tuple)}
        assert tags <= {"div", "pre", "code", "span", "style"}


@compiled
def _compiled_row(x: Any) -> tr:
    return tr(
        td(x, id=x, title=t"{x}"),
        td(html.b("Name: "), t"{x} {x!r}", [x], class_="a", classes=["b", x]),
        td(a("Link", href=f"/{x}"), input(value=x, type="text"), html.script(x)),
        style={"color": "red"},
        id=f"row-{x}",
    )


def _row(x: Any) -> tr:
    return tr(
        td(x, id=x, title=t"{x}"),
        td(html.b("Name: "), t"{x} {x!r}", [x], class_="a", classes=["b", x]),
        td(a("Link", href=f"/{x}"), input(value=x, type="text"), html.script(x)),
        style={"color": "red"},
        id=f"row-{x}",
    )


def test_compiled_functions() -> None:
    for text in TEXTS:
        check(_compiled_row, text, exact=False)
        assert _compiled_row(text).to_html() == _row(text).to_html()


END = "</style><script>alert(1)</script>"


@pytest.mark.parametrize(
    "styles",
    [
        {".a": {"color": END}},
        {".a": {END: "red"}},
        {END: {"color": "red"}},
        {".a": {".b": {"color": END}}},
        {".a": {"--name": END}},
        {".a": {"color": Safe(END)}},
        END,
        f"a {{ color: {END} }}",
        t"a {{ color: {END} }}",
        t"a {{ content: '{END}' }}",
        t"a {{ color: {Safe(END)} }}",
    ],
)
def test_css_cannot_end_the_style_element(styles: Any) -> None:
    page = html.style(styles).to_html()
    assert page.lower().count("</style") == 1
    assert page.endswith("</style>")
    # Inside of svg, browsers read the content as HTML
    assert not re.search(r"<[a-z!?]", page[1:].lower())


def test_theme_cannot_end_the_style_element() -> None:
    theme = LightTheme(fonts=Fonts(primary=END))
    for cache in (False, True):
        page = html.style.load(cache=cache, theme=theme).to_html()
        assert "<script" not in page
        assert page.count("</style") == 1
    assert "<script>alert" not in pages.Head(theme=theme).to_html()


def test_attribute_name_cannot_be_empty() -> None:
    for attrs in ({"attrs": {"": "a onclick=x"}}, {"": "a onclick=x"}):
        with pytest.raises(ValueError, match="name of an attribute is empty"):
            div(**cast(Any, attrs)).to_html()
    assert div(**cast(Any, {"_": "on click"})).to_html() == '<div _="on click"></div>'
    assert div(dataset={"": "x"}).to_html() == '<div data-="x"></div>'


def test_field_named_escape_does_not_turn_escaping_off() -> None:
    class Row:
        escape = True

        def __init__(self) -> None:
            self.escape = False

        def __str__(self) -> str:
            return "<b>"

    row: Any = Row()
    assert div(row, title=row).to_html() == '<div title="&lt;b&gt;">&lt;b&gt;</div>'


@pytest.mark.parametrize(
    ("css", "expected"),
    [
        ("@media (400px<width<700px) {}", "@media (400px< width<700px) {}"),
        ("a > b {} @media (width <= 1px) {}", None),
        ('syntax: "<color>"', r'syntax: "\3c color>"'),
        ("content: '<b></b>'", r"content: '\3c b><\/b>'"),
        ("<!-- a {} -->", " --> a {} -->"),
        ('"<!--"', r'"\3c !--"'),
        ("url(data:image/svg+xml,<svg></svg>)", None),
        ('content: "<b\nc: 1<d', 'content: "\\3c b\nc: 1< d'),
        ("/* don't <b> */ (1px<width)", "/* don't < b> */ (1px< width)"),
        (r"\" (1px<width)", r"\" (1px< width)"),
        (r".\<md {}", r".\3c md {}"),
        (r'"\\<b" "\<b"', r'"\\\3c b" "\3c b"'),
        ("1</**/2", "1< /**/2"),
    ],
)
def test_css_means_the_same(css: str, expected: str | None) -> None:
    if "url" in css:
        expected = r"url(data:image/svg+xml,\3c svg><\/svg>)"
    assert escape_css(css) == (expected or css)
    assert html.style(css).to_html() == f"<style>\n{expected or css}\n</style>"


def test_css_never_has_a_tag() -> None:
    parts = ["<", "</", "<!--", "b", "/", "!", "?", "\\", '"', "'", "/*", "*/", "\n"]
    parts += ["url(", ")", " ", "\r\n", "style>"]
    rng = random.Random(1)  # noqa: S311
    for _ in range(20_000):
        css = escape_css("".join(rng.choices(parts, k=rng.randrange(1, 9))))
        assert not re.search("<[a-z/!?]", css)
        assert escape_css(css) == css
