"""User code that every supported type checker must accept without errors."""

from datetime import date
from typing import (
    Any,
    Generic,
    Literal,
    NotRequired,
    TypeVar,
    Unpack,
    assert_type,
    override,
)

from starlette.datastructures import URL
from typing_extensions import TypedDict

from ludic.attrs import (
    Attrs,
    AttrText,
    GlobalAttrs,
    GlobalAttrsOf,
    HyperlinkAttrs,
    NoAttrs,
)
from ludic.base import BaseElement as BaseElement
from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.forms import (
    FieldMeta,
    Form,
    FormField,
    InputField,
    InputFieldAttrs,
    Option,
    SelectField,
)
from ludic.catalog.headers import H1, Anchor
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import Cluster, Stack
from ludic.catalog.navigation import Navigation, NavItem
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.tables import ColumnMeta, Table, TableHead, TableRow, create_rows
from ludic.catalog.typography import Link, Paragraph
from ludic.compiler import compiled
from ludic.components import Block, Component, ComponentStrict
from ludic.elements import Blank, Element
from ludic.html import (
    a,
    area,
    b,
    body,
    br,
    button,
    details,
    dialog,
    div,
    fieldset,
    form,
    h1,
    h2,
    head,
    hgroup,
    html,
    iframe,
    img,
    input,
    label,
    legend,
    li,
    meta,
    optgroup,
    option,
    output,
    p,
    select,
    selectedcontent,
    slot,
    span,
    style,
    summary,
    svg,
    td,
    textarea,
    title,
    tr,
    ul,
)
from ludic.html import link as head_link
from ludic.styles.types import CSSProperties
from ludic.types import AnyChildren, JavaScript, NoChildren, TAttrs, TChildrenArgs
from ludic.web import Endpoint, LudicApp, Request

app = LudicApp()


class CardAttrs(Attrs):
    heading: str
    level: NotRequired[int]


class Card(Component[AnyChildren, CardAttrs]):
    classes = ["card"]
    styles = style.use(
        lambda theme: {
            ".card": {
                "color": theme.colors.primary,
                "padding": theme.sizes.m,
                "text-align": "center",
            },
            (".card h1", ".card h2"): {"margin": "0"},
        }
    )

    @override
    def render(self) -> div:
        assert_type(self.attrs["heading"], str)
        return div(b(self.attrs["heading"]), *self.children)


class TypedCard(Component[AnyChildren, CardAttrs]):
    """The attributes are checked by every type checker thanks to ``__init__``."""

    def __init__(self, *children: AnyChildren, **attrs: Unpack[CardAttrs]) -> None:
        super().__init__(*children, **attrs)

    @override
    def render(self) -> div:
        return div(*self.children, id=self.attrs["heading"])


class ClosedCardAttrs(TypedDict, closed=True):
    heading: str
    level: NotRequired[int]


class ClosedCard(Component[AnyChildren, ClosedCardAttrs]):
    """Every type checker reports unknown attributes, the TypedDict is closed."""

    def __init__(
        self, *children: AnyChildren, **attrs: Unpack[ClosedCardAttrs]
    ) -> None:
        super().__init__(*children, **attrs)

    @override
    def render(self) -> div:
        return div(*self.children, id=self.attrs["heading"])


class AlpineAttrs(GlobalAttrs, total=False):
    x_data: str


class Alpine(Component[AnyChildren, AlpineAttrs]):
    """Attributes added to the global ones can be passed to elements and components.

    This is why the TypedDicts in ``ludic.attrs`` cannot be closed.
    """

    @override
    def render(self) -> div:
        # mypy does not allow keys that the TypedDict of the element does not declare.
        return div(
            Stack(*self.children, **self.attrs),  # type: ignore[misc]
            **self.attrs,
        )


class LabeledField(Component[NoChildren, InputFieldAttrs]):
    """Merge the attributes first, a repeated keyword argument is an error."""

    @override
    def render(self) -> InputField:
        attrs: InputFieldAttrs = {"label": "Search", **self.attrs, "name": "q"}
        return InputField(**attrs)


class Name(ComponentStrict[str, str, GlobalAttrs]):
    @override
    def render(self) -> span:
        first, last = self.children
        assert_type(first, str)
        return span(t"{first} {last}", **self.attrs)


class Page(ComponentStrict[H1, *tuple[Card, ...], NoAttrs]):
    @override
    def render(self) -> Blank[AnyChildren]:
        return Blank(*self.children)


TItem = TypeVar("TItem", bound=AnyChildren, covariant=True)


class Items(Component[TItem, GlobalAttrs], Generic[TItem]):
    @override
    def render(self) -> ul:
        return ul(*(li(item) for item in self.children), **self.attrs)


class MdButtonAttrs(GlobalAttrs, total=False):
    trailing_icon: bool
    touch_target: Literal["none", "wrapper"]


class MdButton(Element[AnyChildren, MdButtonAttrs]):
    html_name = "md-button"


class SeparatorAttrs(Attrs, total=False):
    size: int


class Separator(Element[NoChildren, SeparatorAttrs]):
    html_name = "md-separator"


class PersonAttrs(Attrs):
    id: int
    name: str


@app.endpoint("/people/{id}")
class Person(Endpoint[PersonAttrs]):
    @classmethod
    async def get(cls, id: int) -> Person:
        return cls(id=id, name="John")

    @classmethod
    async def put(cls, request: Request, id: int) -> Person:
        return cls(id=id, name=str(request.url))

    @override
    def render(self) -> div:
        return div(
            t"Name: {b(self.attrs['name'])}",
            ButtonPrimary("Edit", hx_get=self.url_for(Person).path),
            hx_target="this",
            hx_swap="outerHTML",
        )


class Employee(Person):
    """Inherits the attributes of ``Person``."""

    @override
    def render(self) -> div:
        return div(self.attrs["name"])


# Generic bases at several levels, the subclasses fill in the types
TCardAttrs = TypeVar("TCardAttrs", bound=CardAttrs, covariant=True)


class BaseCard(Component[TItem, TCardAttrs], Generic[TItem, TCardAttrs]):
    @override
    def render(self) -> div:
        return div(b(self.attrs["heading"]), *self.children)


class TextCard(BaseCard[str, TCardAttrs], Generic[TCardAttrs]):
    """Only the children are known here."""


class LinkCardAttrs(CardAttrs):
    to: str


class LinkCard(TextCard[LinkCardAttrs]):
    """Both the children and the attributes are known here."""


class BigLinkCard(LinkCard):
    classes = ["big"]


class Row(ComponentStrict[*TChildrenArgs, TAttrs], Generic[*TChildrenArgs, TAttrs]):
    @override
    def render(self) -> div:
        return div(t"{len(self.children)} columns", **self.attrs_for(div))


class NameRow(Row[str, b, GlobalAttrs]):
    """The types of the children are filled in by a subclass too."""


class CodeField(FormField[NoChildren, InputFieldAttrs]):
    """Based on a generic component of the catalog."""

    @override
    def render(self) -> div:
        return div(input(**self.attrs_for(input)))


CardAlias = Component[str, CardAttrs]


class AliasCard(CardAlias):
    @override
    def render(self) -> div:
        return div(*self.children, id=self.attrs["heading"])


# An inherited ``__init__`` written by hand keeps its own signature
class EmailField(InputField):
    def __init__(self, name: str, **attrs: Any) -> None:
        super().__init__(name=name, type="email", **attrs)


class WorkEmailField(EmailField):
    """Inherits ``__init__`` from ``EmailField``."""


@app.get("/")
async def index(request: Request) -> HtmlPage:
    return HtmlPage(
        Head(title="Home"),
        Body(
            Stack(H1("Home", anchor=True), Paragraph(t"Hello {b('you')}")),
            htmx_version="2",
        ),
        lang="en",
    )


page = html(head(title("Title")), body(p("Text"), br(), id="body"))
card = Card("Text", b("bold"), t"t-string {b('x')}", 1, heading="Hi", level=2)
typed_card = TypedCard("Text", heading="Hi")
closed_card = ClosedCard("Text", heading="Hi", level=1)
alpine = Alpine("Text", x_data="{}", id="alpine")
labeled_field = LabeledField(type="search")
name = Name("John", "Doe", id="name", class_="big", hx_get="/name")
strict_page = Page(H1("Title"), Card(heading="1"), Card(heading="2"))
items = Items[str]("a", "b", id="items")
md_button = MdButton("Next", span("x", slot="icon"), trailing_icon=True, id="next")
separator = Separator(size=1)
link = Link("Docs", to="https://getludic.dev", external=True)
anchor = a("Docs", href="/docs", target="_blank", aria_label="Docs")
rel = div(
    a("Me", href="/", rel="me"),
    a("Me", href="/", rel="me noopener"),
    a("Ad", href="/", rel="noopener noreferrer sponsored"),
    area(href="/", rel="noopener noreferrer"),
    form(rel="noopener noreferrer"),
    head_link(rel="alternate stylesheet", href="/high-contrast.css"),
    head_link(rel="privacy-policy", href="/privacy"),
    head_link(rel="webmention", href="/webmention"),
)
autofill = div(
    input(type="email", autocomplete="email"),
    input(autocomplete="section-blue shipping street-address"),
    input(autocomplete="off"),
)
dialog_form = form(
    input(type="submit", formmethod="dialog"),
    button("Close", formmethod="dialog"),
    method="dialog",
)
sandbox = iframe(sandbox="allow-forms allow-scripts", referrerpolicy="strict-origin")
image = img(src="/x.png", referrerpolicy="strict-origin-when-cross-origin")
editable = div("x", contenteditable="plaintext-only")
fixed = div("x", contenteditable=False, draggable=True, spellcheck=False)
payload: dict[str, int] = {"id": 5}
sent = button("x", hx_vals={"id": 5, "tags": ["a"]}, hx_headers={"X-Token": "x"})
sent_later = button("x", hx_vals=payload, hx_headers="js:{a: 1}")
ranges = div(
    input(type="number", min=0, max=10, step=1),
    input(type="number", min=-0.5, max=0.5, step=0.01),
    input(type="number", step="any"),
    input(type="date", min="2026-01-01", max="2026-12-31", step=7),
    input(type="time", min="09:00", max="17:30"),
)
drawing = svg(svg(width=24, height=1.5), width="100%", height="2em")
htmx_history = div(
    div(hx_push_url=True),
    div(hx_push_url=False),
    div(hx_push_url="/account?tab=home"),
    div(hx_push_url=URL("https://example.com/account")),
    div(hx_replace_url=True),
    div(hx_replace_url="/account"),
    hx_history_elt=True,
)
htmx_boost = div(div(hx_boost="swap:outerSync target:#main"), hx_boost=bool("x"))
htmx_oob = div(div(hx_swap_oob="beforeend:#rows"), hx_swap_oob=True)
hidden = div("x", div(hidden="until-found"), div(hidden="true"), hidden=bool("x"))
popover = div("x", div(popover="manual"), div(popover="hint"), popover=bool("x"))
interactive = div(
    button("Open", type="button", commandfor="dlg", command="show-modal"),
    button("Close", type="button", commandfor="dlg", command="request-close"),
    button("Menu", type="button", commandfor="menu", command="toggle-popover"),
    button("Custom", type="button", commandfor="dlg", command="--refresh"),
    ButtonPrimary("Open", type="button", commandfor="dlg", command="show-modal"),
    dialog("Body", id="dlg", closedby="any"),
    dialog("Body", closedby="closerequest"),
    dialog("Body", closedby="none"),
    details(summary("Q"), "A", name="faq"),
)
htmx_flags = div("x", div(hx_disable="this"), hx_disable=True, hx_preserve=True)
aria = div(
    input(aria_invalid="true", aria_errormessage="error", aria_required="true"),
    input(aria_invalid="spelling", aria_autocomplete="list", aria_activedescendant="a"),
    button("Menu", aria_haspopup="menu", aria_expanded="false", aria_controls="menu"),
    button("Menu", aria_expanded=bool("x"), aria_pressed=False, aria_checked="mixed"),
    div("x", role="tab", aria_selected=True),
    div("x", role="slider", aria_valuemin=0, aria_valuemax=1, aria_valuenow=0.5),
    div("x", role="heading", aria_level=2, aria_relevant="additions text"),
    InputField(name="email", aria_invalid="true"),
)
wrap: CSSProperties = {"white-space": "pre-wrap"}
wrapped = div("x", style=wrap)
modern: CSSProperties = {
    "accent-color": "red",
    "appearance": "none",
    "container-type": "inline-size",
    "inset-inline": 0,
    "row-gap": "1rem",
    "scale": 1.5,
    "-webkit-line-clamp": 3,
}
extra = div("x", attrs={"@click": "open = true"}, style={"color": "red"})
alpine_data: dict[str, bool] = {"open": False}
alpine_elements = div(
    div(attrs={"x-data": {"open": False, "tags": ["a"], "user": {"id": 1}}}),
    div(attrs={"x-data": alpine_data, "x-init": "load()", ":key": 1, "x-show": True}),
    div(attrs={":items": [{"id": 1}, 2.5, None], "x-text": t"{'a'}"}),
    div(attrs={"x-bind": {"@click": t"save({1})", "title": "a"}}),
    attrs={"x-data": {}},
)
box = Block(Cluster(ButtonPrimary("Save", type="submit", classes=["large"])))


def error_attrs(name: str, error: str | None) -> GlobalAttrs:
    if not error:
        return {}
    return {"aria_invalid": "true", "aria_describedby": f"{name}-error"}


menu = Navigation(NavItem("Home", to="/", active=True))
search_form = Form(InputField(name="q", label="Search", type="text"), method="post")
field = input(name="q", type="text", required=True)
phrasing = form(
    output("5", for_="a b", name="sum"),
    output(b("5"), " apples"),
    output(t"{b('5')} apples"),
    fieldset(legend(h2("Contact"))),
    fieldset(legend("Name ", span("(required)")), legend(t"Name {b('*')}")),
    select(
        option("Plain", value="1"),
        option(img(src="/cz.svg", alt=""), span("Czechia"), value="cz"),
        option(div(t"{b('Slovakia')} (SK)"), value="sk"),
        optgroup(legend(b("Others")), option("Other")),
    ),
)
heading = hgroup(h1("Ludic"), p("Documentation"), id="top")
placeholder = slot(b("Untitled"), " page", name="title")
picker = select(button(selectedcontent(class_="flag")), option(b("One")))
shop_title = title(t"{'Ludic'} | Shop")
letter = textarea(t"Dear {'Joe'},", 1, name="letter")
country_field = SelectField(
    Option("Plain", value="1"),
    Option(span("Czechia"), " (CZ)", value="cz"),
    Option(t"{b('Slovakia')} (SK)", value="sk"),
    name="country",
)
table = Table(TableHead("Name", "Age"), TableRow("John", 42), TableRow("Jane", 23))
linked_styles = Head(title="Hi", styles_url="/styles.css")
tr_table: Table[TableHead, tr] = Table(TableHead("Name"), *[tr(td("John"))])
typed_table = Table[TableHead, TableRow](TableHead("Name"), TableRow("John"))
employee = Employee(id=1, name="Jane")
link_card = LinkCard("Text", heading="Hi", to="/")
invalid_input = input(name="email", **error_attrs("email", "Required"))
invalid_field = InputField(name="email", **error_attrs("email", None))
big_link_card = BigLinkCard("Text", heading="Hi", level=1, to="/")
name_row = NameRow("John", b("Doe"), id="row")
alias_card = AliasCard("Text", heading="Hi")
email_field = WorkEmailField("email", label="Work email")
code_field = CodeField(name="code", label="Code", maxlength=6)
heading_anchor = Anchor("#", target="home", id="link", hx_get="/", title=None)

assert_type(card.attrs, CardAttrs)
assert_type(name.children, tuple[str, str])
assert_type(big_link_card.attrs, LinkCardAttrs)
assert_type(name_row.children, tuple[str, b])


# T-strings in attributes
number = 1
tstring_attributes = div(
    div(id=t"row-{number}", class_=t"row row-{number}", title=t"No. {number:03d}"),
    div(aria_label=t"Row {number}", dataset={"id": t"{number}"}, attrs={"@x": t"x"}),
    div(hx_get=t"/rows/{number}", hx_target=t"#row-{number}", hx_vals=t"{number}"),
    div(on_click=t"open({number})"),
    a("x", href=t"/people/{number}"),
    img(src=t"/{number}.png", alt=t"Photo {number}"),
    form(input(name=t"n-{number}", value=t"{number}"), action=t"/{number}"),
    label(for_=t"n-{number}"),
    Link("x", to=t"/people/{number}"),
    NavItem("x", to=t"/people/{number}", id=t"nav-{number}"),
    ButtonPrimary("x", hx_delete=t"/people/{number}", hx_target=t"#p-{number}"),
    H1("x", id=t"h-{number}"),
    InputField(name=t"n-{number}", label=t"Name {number}"),
)


class Box(Component[AnyChildren, GlobalAttrsOf[AttrText]]):
    """Passes the attributes on, so it can accept t-strings."""

    @override
    def render(self) -> div:
        assert_type(self.attrs["id"], AttrText)
        return div(*self.children, **self.attrs)


# A parser can return any type
date_field = FieldMeta(type="date", parser=date.fromisoformat)
date_column = ColumnMeta(parser=date.fromisoformat)

# None leaves an attribute out
is_active = bool(number)
home = a("Home", href="/", aria_current="page" if is_active else None)
unset = input(
    name="x",
    id=None,
    style=None,
    classes=None,
    disabled=is_active or None,
    hx_get=None,
    aria_invalid="true" if is_active else None,
)
with_error = div(
    "x",
    p("Wrong") if is_active else None,
    [b(name) if name else None for name in ("a", "")],
)
with_none = [
    Blank("x", None),
    Stack(None, "x"),
    title("x", None),
    Form(input(name="x"), p("Wrong") if is_active else None),
]
styled = div(style={"color": "red"} if is_active else None, dataset=None)
unset_in_catalog = [
    Link("x", to="/", external=None, aria_current=None),
    InputField(name="x", label=None, error=None, value=None),
    Table(TableHead("x"), head_attrs=None, id=None),
    Block("x", id=None),
    Body(htmx_version=None),
    Body("x", hx_boost="true", class_="a", style={"color": "red"}, data_theme="dark"),
    Link("x", to="/", class_="big", rel="next", data_id=1),
]


class Reader(Component[AnyChildren, InputFieldAttrs]):
    """The attributes of components have no None."""

    @override
    def render(self) -> div:
        assert_type(self.attrs["id"], str)
        assert_type(self.attrs["inert"], bool)
        assert_type(self.attrs.get("name"), str | None)
        return div(InputField(**self.attrs))


box_with_tstring = Box("x", id=t"box-{number}")


class PlainText(Component[AnyChildren, AlpineAttrs]):
    """Works with the texts of its attributes, so they have to stay ``str``."""

    @override
    def render(self) -> a:
        assert_type(self.attrs["id"], str)
        classes: list[str] = self.attrs.get("classes", [])
        classes.append("x")
        attrs: HyperlinkAttrs = {"href": "#" + self.attrs["id"].lower()}
        attrs["title"] = self.attrs.get("title", "") + self.attrs["x_data"]
        attrs["classes"] = classes
        return a(*self.children, **attrs)


class SmallButton(ButtonPrimary):
    @override
    def render(self) -> button:
        assert_type(self.attrs["name"], str)
        return button(*self.children, **self.attrs)


people: dict[int, PersonAttrs] = {}
people_table = Table(*create_rows(people.values(), spec=PersonAttrs))
people_rows = create_rows((person for person in people.values()), spec=PersonAttrs)


def merge(names: list[str], data: dict[str, str], **attrs: Unpack[GlobalAttrs]) -> div:
    merged: GlobalAttrs = {**attrs, "classes": names, "dataset": data, "attrs": data}
    return div(li("x", classes=names, dataset=data, attrs=data), **merged)


global_attrs: GlobalAttrs = {"class_": "x"}

# Names with data_ have the values of dataset, which mypy knows only from the plugin
div(data_id=1, data_name="x", data_text=t"{1}", data_on=True, data_none=None)
div(data_id=1, **global_attrs)
meta(data_id=1.5)

# Names with hx_on_ have the type of hx_on
div(hx_on_click="x", hx_on__after_request=t"{1}", hx_on_blur=None)
button("x", hx_on_click=JavaScript("x"), hx_on__before_request="x", **global_attrs)
ButtonPrimary("x", hx_on_click=t"{1}", hx_on__load=JavaScript("x"), hx_on_blur=None)
Items("x", hx_on_click="x", hx_on__load=JavaScript("x"), hx_on_blur=None)
Box("x", hx_on_click=t"{1}")


class CardPairs(Component[NoChildren, CardAttrs]):
    @override
    def render(self) -> Pairs:
        return Pairs(items=self.attrs.items())


Pairs(items={"name": "x", "age": 1}.items())
Pairs(items=[("name", "x"), ("age", 1)])
Stack("x", data_id=1, id="x")
PlainText("x", id="X", x_data="{}", data_id="x")
plain_text = PlainText("x", id="X", x_data="{}")
small_button = SmallButton("x", name="x")
merged = merge(["x"], {"a": "b"}, id="x")
assert_type(div().attrs, GlobalAttrs)


# Compiled functions
@compiled
def PersonRow(id: int, name: str, *, active: bool = True) -> tr:
    return tr(td(name), td("Yes" if active else "No"), id=f"person-{id}")


class PersonList(Component[AnyChildren, GlobalAttrs]):
    @override
    @compiled
    def render(self) -> div:
        return div(h2("People"), *self.children)


assert_type(PersonRow(1, "Joe", active=False), tr)
assert_type(PersonList().render(), div)
compiled_in_elements = div(b("People"), PersonRow(1, name="Joe"))
compiled_in_a_component = Table[TableHead, tr](TableHead("Name"), PersonRow(1, "Joe"))

# A list, a tuple or a generator of children
rows = [li("a"), li("b")]
ul(rows, li("c"), *rows)
ul(li(name) for name in ("a", "b"))
ul(map(li, ["a", "b"]))
ul(reversed(rows))
ul(iter(rows))
Stack(map(li, ["a"]), reversed(rows))
p(("a", 1, b("x")), [b("y")], t"{rows}")
Card([b("x"), "y"], heading="x")
TypedCard("x", heading="x")
Blank([b("x")])
