"""User code with mistakes that type checkers must report.

``type: ignore`` marks what mypy with the Ludic plugin reports, ``ty: ignore`` what ty
reports. Both checkers warn about unused comments, so checking this file fails when one
of them stops reporting a mistake. A line without ``ty: ignore`` is a mistake that ty
misses. When ty starts to report it, the check fails too and the comment can be added.

This module is only type-checked, never imported.
"""

from typing import Any, cast, override

from ludic import catalog as c
from ludic import svg
from ludic.attrs import Attrs
from ludic.catalog.buttons import Button, ButtonLink, ButtonPrimary
from ludic.catalog.charts import BarChart
from ludic.catalog.forms import (
    ChoiceField,
    Fields,
    InputField,
    SelectField,
    TextAreaField,
)
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import Box, Cluster, Stack
from ludic.catalog.messages import Message
from ludic.catalog.navigation import Navigation
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.tables import Table, TableHead
from ludic.catalog.tabs import Tabs
from ludic.catalog.typography import Link
from ludic.compiler import compiled
from ludic.components import Component
from ludic.html import (
    a,
    b,
    body,
    br,
    button,
    details,
    dialog,
    div,
    dl,
    dt,
    form,
    head,
    hgroup,
    html,
    iframe,
    img,
    input,
    li,
    option,
    p,
    script,
    selectedcontent,
    slot,
    style,
    td,
    textarea,
    title,
    tr,
    ul,
)
from ludic.styles.themes import Colors, Fonts, LightTheme
from ludic.styles.types import CSSProperties
from ludic.types import AnyChildren
from ludic.web import Endpoint
from ludic.web.parsers import Parser

from .valid import (
    AliasCard,
    BigLinkCard,
    Card,
    CardAttrs,
    ClosedCard,
    CodeField,
    Employee,
    Items,
    LinkCard,
    MdButton,
    Name,
    NameRow,
    Person,
    Separator,
    TextCard,
    TypedCard,
    WorkEmailField,
)

# Attributes of elements
div("x", id=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", hx_swap=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", style={"colr": "red"})  # type: ignore[typeddict-unknown-key]  # ty: ignore[invalid-argument-type, unknown-typed-dict-constructor-key]
a("x", aria_current="pages" if __debug__ else None)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
a("x", nothing=None)  # type: ignore[call-arg]
Link("x", to=None)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Card("x", heading=None)  # type: ignore[arg-type]
div("x", popover="popover")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
button("x", commandfor=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
button("x", command=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
dialog("x", closedby="invalid")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
details("x", name=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
# These apply whenever they are present, even as "false"
div("x", hidden="false")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", hx_preserve=False)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", hx_disable=False)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", draggable="yes")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", aria_hidden=True)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", aria_expanded="mixed")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", spellcheck=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", hx_vals=5)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", hx_vals=["x"])  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
input(type="nope")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
a("x", rel=True)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", contenteditable="plaintext")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
form(method="put")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
iframe(sandbox=True)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
img(referrerpolicy="same")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
input(autocomplete=False)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
input(max=["2026-12-31"])  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
input(step="0.1 px")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", hx_swap_oob=False)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", hx_history_elt=False)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", hx_boost=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
input(aria_invalid=True)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
input(aria_invalid="yes")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", aria_level="2")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
# T-strings are texts, so the attributes with keywords and numbers do not accept them
input(type=t"{'text'}")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
button("x", type=t"{'submit'}")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
form(method=t"{'post'}")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", contenteditable=t"{'true'}")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", tabindex=t"{1}")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", classes=[t"{'x'}"])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
Card("x", heading=t"{'x'}")  # type: ignore[arg-type]
TypedCard("x", heading=t"{'x'}")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
# ty accepts unknown attributes on purpose, because the TypedDicts are not closed. The
# typing spec allows that: https://github.com/astral-sh/ty/issues/4212
div("x", href="/")  # type: ignore[call-arg]
input(type="button", commandfor="dlg")  # type: ignore[call-arg]

# Children of elements
br("x")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
title(b("x"))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
textarea(b("x"))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
hgroup("x")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
selectedcontent("x")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
slot(name=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
script(b("x"))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
ul("x")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
ul(["x"])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
ul(name for name in "ab")  # type: ignore[misc]  # ty: ignore[invalid-argument-type]
title(map(b, ["x"]))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
ul(reversed(["x"]))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
title([b("x")])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
dl("text")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
ul(li("a"), "b")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
ul([["x"]])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
ul([name] for name in "ab")  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
dl((dt(x), x) for x in "ab")  # type: ignore[misc]  # ty: ignore[invalid-argument-type]
title([[b("x")]])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
TextCard([["x", b("x")]], heading="x")  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
br([])  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
p({"x"})  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
TextCard("x", None)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
p([None, {"a": 1}])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
html(body())  # type: ignore[call-arg, arg-type]  # ty: ignore[missing-argument]
html(head(), body(), p())  # type: ignore[call-arg, arg-type]  # ty: ignore[too-many-positional-arguments]

# Children of components
Name("John")  # type: ignore[call-arg]  # ty: ignore[missing-argument]
Name("John", b("Doe"))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Button("x", kind="error")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
ButtonLink("x", to="/", size="s")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Message("x", kind="primary")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Box("x", invert="yes")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
InputField("x")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Separator("x")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Items[str](b("x"))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]

# Attributes of components without ``__init__``, only the mypy plugin checks them
Card("x", heading=1)  # type: ignore[arg-type]
Card("x", headng="x", heading="x")  # type: ignore[call-arg]
Card("x")  # type: ignore[call-arg]
Name("John", "Doe", href="/")  # type: ignore[call-arg]
MdButton("x", touch_target="nope")  # type: ignore[arg-type]
Separator(sise=1)  # type: ignore[call-arg]

# Attributes of catalog components, all of them have ``__init__``
Link("x")  # type: ignore[call-arg]  # ty: ignore[missing-argument]
Link("x", to=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Link("x", to="/", href="/")  # type: ignore[call-arg]
ButtonPrimary("x", type="nope")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
ButtonPrimary("x", commandfor=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
InputField(label=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Stack("x", id=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Stack("x", gap=8)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Cluster("x", justify="between")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div("x", attrs={"x-data": {1, 2}})  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
Table(TableHead("x"), head_attrs={"id": 1})  # type: ignore[typeddict-item]  # ty: ignore[invalid-argument-type]

# The same for components with indirect or generic bases
Person(id="1", name="John")  # type: ignore[arg-type]
Person(id=1)  # type: ignore[call-arg]
Person(id=1, name="John", age=42)  # type: ignore[call-arg]
Employee(id=1, nme="John", name="John")  # type: ignore[call-arg]
LinkCard("x", heading="x")  # type: ignore[call-arg]
LinkCard(b("x"), heading="x", to="/")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
BigLinkCard("x", heading="x", to=1)  # type: ignore[arg-type]
CodeField(nme="code")  # type: ignore[call-arg]
CodeField(name="code", type="nope")  # type: ignore[arg-type]
NameRow("John", b("Doe"), href="/")  # type: ignore[call-arg]
NameRow("John", "Doe")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
AliasCard("x", heading=1)  # type: ignore[arg-type]
WorkEmailField()  # type: ignore[call-arg]  # ty: ignore[missing-argument]

# Attributes of components with ``__init__``
TypedCard("x", heading=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
TypedCard("x")  # type: ignore[call-arg]  # ty: ignore[missing-argument]
TypedCard("x", headng="x", heading="x")  # type: ignore[call-arg]

div("x", style={"accent-colour": "red"})  # type: ignore[typeddict-unknown-key]  # ty: ignore[invalid-argument-type, unknown-typed-dict-constructor-key]
# Browsers ignore a length without a unit
div("x", style={"margin": 5})  # type: ignore[typeddict-item]  # ty: ignore[invalid-argument-type]
div("x", style={"margin": 0.5})  # type: ignore[typeddict-item]  # ty: ignore[invalid-argument-type]
div("x", style={"color": 0})  # type: ignore[typeddict-item]  # ty: ignore[invalid-argument-type]
div("x", style={"transition-delay": 0})  # type: ignore[typeddict-item]  # ty: ignore[invalid-argument-type]
style({"p": {"margin": 5}})  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
div("x", style={"display": "blok"})  # type: ignore[typeddict-item]  # ty: ignore[invalid-argument-type]
div("x", style={"position": "absolut"})  # type: ignore[typeddict-item]  # ty: ignore[invalid-argument-type]
style({"p": {"text-align": "middle"}})  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
div("x", style={"appearance": "nope"})  # type: ignore[typeddict-item]  # ty: ignore[invalid-argument-type]

HtmlPage(Head(), Body(), lang=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]

# With a closed TypedDict, ty reports unknown attributes too
ClosedCard("x", headng="x", heading="x")  # type: ignore[call-arg]  # ty: ignore[unknown-argument]


# Inside of components
class Broken(Component[AnyChildren, CardAttrs]):
    @override
    def render(self) -> div:
        self.attrs["nope"]  # type: ignore[typeddict-item]  # ty: ignore[invalid-typed-dict-key]
        return p(self.attrs["heading"])  # type: ignore[return-value]  # ty: ignore[invalid-explicit-return]


class BrokenEndpoint(Endpoint[CardAttrs]):
    @classmethod
    def get(cls) -> BrokenEndpoint:
        return cls(headng="x")  # type: ignore[call-arg]

    @override
    def render(self) -> div:
        return div()


def local() -> None:
    class LocalCard(TextCard[CardAttrs]):
        pass

    LocalCard("x", heading="x")
    LocalCard("x", heading=1)  # type: ignore[arg-type]


def heading_level(card: Card) -> str:
    return card.attrs["level"]  # type: ignore[return-value]  # ty: ignore[invalid-explicit-return]


# Names with data_ have the values of dataset and the other names are still checked
div(data_id=[1])  # type: ignore[arg-type]
div(data_id=1, clas="x")  # type: ignore[call-arg]
div(data_id=1, hx_gett="/")  # type: ignore[call-arg]
div(data_id=1, id=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
div(datas_id=1)  # type: ignore[call-arg]
div(hx_on_click=1)  # type: ignore[arg-type]
div(hx_onclick="x")  # type: ignore[call-arg]
ButtonPrimary("x", hx_on__after_request=1)  # type: ignore[arg-type]
Pairs(items=[("a", object())])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
Link("x", to="/", data_id=1, href="/")  # type: ignore[call-arg]
Body("x", hx_boost="true", clas="y")  # type: ignore[call-arg]


# Fields without a value
ChoiceField(choices=[("r", "Red")], value="r")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
SelectField(name="color", value="r")  # type: ignore[call-arg]
TextAreaField(name="note", value="x")  # type: ignore[call-arg]

# Fields one by one
one = Fields()
one("email", autocomplet="email")  # type: ignore[call-arg]
one("email", type="emial")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
one("E-mail", "email")  # type: ignore[call-arg]  # ty: ignore[too-many-positional-arguments]
one("size", options=[1])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]


# Rows of a table
Table([1, 2])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
Table([{"Name": "Ann"}], sort=["Name"])  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Table([{"Name": "Ann"}], empty=[1])  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]


# Compiled functions
@compiled
def PersonRow(id: int, *, name: str) -> tr:
    return tr(td(name, id))


PersonRow("1", name="Joe")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
PersonRow(1, name=None)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
PersonRow(1, nam="Joe")  # type: ignore[call-arg]  # ty: ignore[missing-argument, unknown-argument]
PersonRow(1)  # type: ignore[call-arg]  # ty: ignore[missing-argument]
print(PersonRow(1, name="Joe").nope)  # type: ignore[attr-defined]  # ty: ignore[missing-attribute]
img(PersonRow(1, name="Joe"))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]


@compiled  # type: ignore[type-var]  # ty: ignore[invalid-argument-type]
def text(name: str) -> str:
    return name


# Menus from dictionaries
Navigation({"Home": 1})  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
Navigation([("Home", 1)])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
Tabs({"First": object()})  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
Pairs(["Ann"])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
BarChart({"Mon": "x"})  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
BarChart({"Mon": 1}, kinds={"Mon": "bad"})  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
BarChart([1, 2])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
BarChart({"Mon": 1}, format=5)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]

# Pages without a head and a body
HtmlPage("x", titel="Orders")  # type: ignore[call-arg]
HtmlPage("x", title=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]

# All components under one name
c.Tabel  # type: ignore[attr-defined]  # ty: ignore[missing-attribute]  # noqa: B018
c.Link("x", to=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
# Themes
Colors(primary=5)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
Colors(primry="#5b21b6")  # type: ignore[call-arg]  # ty: ignore[unknown-argument]
Fonts(size=1.125)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
gap: CSSProperties = cast(Any, {"--my-gap": "1rem"})
LightTheme(styles={"a": gap | CSSProperties({"colr": "red"})})  # type: ignore[typeddict-unknown-key]  # ty: ignore[unknown-typed-dict-constructor-key]
LightTheme(styles={"a": gap, "b": {"colr": "red"}})  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]
LightTheme(styles={"th": {"colr": "red"}})  # type: ignore[dict-item]  # ty: ignore[invalid-argument-type]

# Values are texts and numbers
input(value=[1])  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
svg.rect(widht=5)  # type: ignore[call-arg]
svg.rect(width=[5])  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
svg.text("Mon", text_anchor="center")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
option("One", value={})  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]

# A dictionary has only one value for a name
Parser[Attrs]({"title": "Emma"})  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
