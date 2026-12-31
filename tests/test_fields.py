"""``Fields`` creates the same fields as ``create_fields``, but one at a time."""

import re
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Annotated, Any, cast

import pytest
from starlette.datastructures import FormData, QueryParams

from ludic.attrs import Attrs
from ludic.catalog.cards import Card
from ludic.catalog.forms import (
    ChoiceField,
    FieldMeta,
    Fields,
    Form,
    InputField,
    Option,
    SelectField,
    TextAreaField,
    create_fields,
)
from ludic.catalog.layouts import Grid, Hero
from ludic.catalog.lists import Item
from ludic.html import b, optgroup
from ludic.html import option as html_option
from ludic.styles.collect import format_styles, from_components
from ludic.styles.themes import LightTheme
from ludic.web.parsers import Parser

from .forms import submitted_data
from .styles.cascade import match, parse_html

SIZES = {"s": "Small", "m": "Medium"}


class OrderAttrs(Attrs, total=False):
    name: Annotated[str, FieldMeta(label="Full name", attrs={"maxlength": 9})]
    price: Annotated[Decimal, FieldMeta(type="number")]
    size: Annotated[
        str,
        FieldMeta(
            kind="select",
            attrs={"options": [{"value": "s"}, {"value": "m", "label": "Medium"}]},
        ),
    ]
    note: Annotated[str, FieldMeta(kind="textarea")]
    gift: Annotated[bool, FieldMeta(kind="checkbox", label="As a gift")]
    secret: Annotated[str, FieldMeta(type="password")]


@dataclass
class Order:
    name: str = "Ann"
    size: str | None = None


def get_chosen(html: str) -> list[str]:
    """Get the values of the options and choices that are selected."""
    return re.findall(r'value="(\w*)" (?:selected|checked)=', html)


def test_field_has_its_value_and_error() -> None:
    field = Fields({"first_name": "<Ann>"}, {"first_name": "Too short", "x": "No"})
    assert field("first_name", autocomplete="given-name", id="me").to_html() == (
        '<div class="form-field"><label for="me">First name</label>'
        '<input value="&lt;Ann&gt;" type="text" autocomplete="given-name" id="me" '
        'name="first_name" aria-invalid="true" aria-describedby="me-error">'
        '<p id="me-error" class="form-error">Too short</p></div>'
    )
    assert Fields()("name", label="Your name").to_html() == (
        '<div class="form-field"><label for="name">Your name</label>'
        '<input type="text" name="name" id="name"></div>'
    )


def test_types_of_fields() -> None:
    field = Fields({"note": "Hi", "size": "m"})
    assert isinstance(field("email", type="email"), InputField)
    assert isinstance(field("size", options=SIZES), SelectField)
    assert isinstance(field("size", options=SIZES, type="radio"), ChoiceField)
    note = field("note", type="textarea", rows=3)
    assert isinstance(note, TextAreaField)
    assert '<textarea rows="3" name="note" id="note">Hi</textarea>' in note.to_html()


@pytest.mark.parametrize("type_", [None, "radio"])
def test_options(type_: Any) -> None:
    chosen = Fields({"size": "m"})("size", options=SIZES, type=type_).to_html()
    assert get_chosen(chosen) == ["m"]
    # A browser starts with the first option, but with none of the radio buttons
    names = Fields({"size": "m"})("size", options=["s", "m"], type=type_).to_html()
    same = Fields({"size": "m"})("size", options={"s": "s", "m": "m"}, type=type_)
    assert names == same.to_html()
    empty = Fields()("size", options=SIZES, type=type_).to_html()
    assert get_chosen(empty) == []
    assert empty.count("value=") == 2


def test_values_of_a_record_do_not_change_when_saved() -> None:
    assert submitted_data(Fields(Order())("size", options=SIZES).to_html()) == {
        "size": ""
    }
    for value in ("old", 7):
        html = Fields({"size": value})("size", options=SIZES).to_html()
        assert submitted_data(html) == {"size": str(value)}
    html = Fields(FormData(size="hacked"))("size", options=SIZES).to_html()
    assert "hacked" not in html and submitted_data(html) == {"size": ""}


def test_choices_have_elements_and_their_own_ids() -> None:
    field = Fields({"pay": "card"}, {"pay": "Not today"})
    html = field(
        "pay",
        type="radio",
        options={"card": t"{b('Card')}, <now>", "cash": b("Cash")},
        required=True,
    ).to_html()
    assert '<label for="pay-card"><b>Card</b>, &lt;now&gt;</label>' in html
    assert '<label for="pay-cash"><b>Cash</b></label>' in html
    assert html.count('required="required"') == 2
    assert 'aria-describedby="pay-error"' in html and "Not today" in html
    assert get_chosen(html) == ["card"]


def test_a_choice_can_be_a_row() -> None:
    note = t"{b('Two')} days"
    ways: Any = {"post": Item("Post", note=note, side="€4", id="x"), "shop": "Shop"}
    html = Fields({"way": "post"})("way", type="radio", options=ways).to_html()
    choices = html[html.index('<div id="x"') :]
    assert choices.startswith(
        '<div id="x" class="entry choice-field">'
        '<input id="way-post" value="post" checked="checked" name="way" type="radio">'
        '<label for="way-post"><div class="entry-row"><div>'
        '<div class="entry-name">Post</div>'
        '<div class="entry-note"><b>Two</b> days</div></div>'
        '<div class="entry-side">€4</div></div></label></div>'
    )
    # All of them are rows, as in a list
    assert choices.count('class="entry choice-field"') == 2
    assert '<div class="entry-name">Shop</div>' in choices
    own = Option(Item("Van", side="€9"), value="van", disabled=True)
    html = ChoiceField(name="way", choices=[own], type="checkbox").to_html()
    assert 'disabled="disabled"' in html and '<div class="entry-side">€9</div>' in html
    with pytest.raises(TypeError, match="type='radio'"):
        Fields()("way", options=ways)


def test_checkbox() -> None:
    html = Fields({"ok": True}, {"ok": "Tick it"})(
        "ok", type="checkbox", label="I agree"
    ).to_html()
    assert html == (
        '<div class="form-field"><label for="ok">I agree</label><input '
        'checked="checked" type="checkbox" name="ok" id="ok" aria-invalid="true" '
        'aria-describedby="ok-error">'
        '<p id="ok-error" class="form-error">Tick it</p></div>'
    )
    assert "checked=" not in Fields(QueryParams("a=1"))("ok", type="checkbox").to_html()
    assert "checked=" in Fields(QueryParams("ok=on"))("ok", type="checkbox").to_html()
    unlabeled = Fields()("ok", type="checkbox", label=None).to_html()
    assert "<label" not in unlabeled and 'aria-label="Ok"' in unlabeled


def test_a_placeholder_is_the_name_of_a_field_without_a_label() -> None:
    field = Fields()
    attrs: Any = {"type": "search", "label": None, "placeholder": "Search by name"}
    html = field("q", **attrs).to_html()
    assert 'aria-label="Search by name"' in html and "<label" not in html
    html = field("q", aria_label="Find", **attrs).to_html()
    assert 'aria-label="Find"' in html and html.count("aria-label") == 1
    html = field("q", type="search", placeholder="Name").to_html()
    assert "aria-label" not in html


@pytest.mark.parametrize(
    "values",
    [{"secret": "xyz", "photo": "xyz"}, FormData({"secret": "xyz", "photo": "xyz"})],
)
def test_secrets_do_not_come_back(values: Any) -> None:
    for spec in (None, OrderAttrs):
        field: Any = Fields(values, spec=spec)
        assert "xyz" not in field("secret", type="password").to_html()
        assert "xyz" not in field("photo", type="file").to_html()
    assert "xyz" not in Fields(values, spec=OrderAttrs)("secret").to_html()


def test_defaults_are_only_for_missing_values() -> None:
    default, sent = Fields({}), Fields({"count": "0", "note": "", "ok": False})
    for field, count, note in ((default, "1", "Hi"), (sent, "0", "")):
        html = field("count", type="number", value="1").to_html()
        assert submitted_data(html) == {"count": count}
        text = field("note", type="textarea", value="Hi").to_html()
        assert submitted_data(text) == {"note": note}
    assert "checked=" in default("ok", type="checkbox", checked=True).to_html()
    assert "checked=" not in sent("ok", type="checkbox", checked=True).to_html()


def test_hidden_field_has_no_label() -> None:
    html = Fields({"sort": "-date"})("sort", type="hidden").to_html()
    assert "<label" not in html and "aria-label" not in html
    assert submitted_data(html) == {"sort": "-date"}


@pytest.mark.parametrize(
    "values",
    [
        {"name": "Ann", "price": Decimal("1.5"), "size": "m", "note": "x", "gift": 1},
        FormData(name="Ann", price="1.5", size="m", note="x", gift="on"),
        FormData(),
    ],
)
def test_spec_gives_the_same_fields_as_create_fields(values: Any) -> None:
    field = Fields(values, {"name": "No"}, spec=OrderAttrs)
    fields = create_fields(
        values, spec=OrderAttrs, errors={"name": "No"}, all_fields=True
    )
    names = ("name", "price", "size", "note", "gift", "secret")
    for name, expected in zip(names, fields, strict=True):
        if name != "size" or values:
            assert field(name).to_html() == expected.to_html()


def test_metadata_have_the_same_options_and_types() -> None:
    def create(name: str, **attrs: Any) -> str:
        spec: Any = type("Spec", (Attrs,), {"__annotations__": {}})
        spec.__annotations__ = {name: Annotated[str, FieldMeta(**attrs)]}
        values = {name: "m"}
        field: Any = create_fields(values, spec=spec, errors={name: "No"})[0]
        html = Fields(values, {name: "No"}, spec=spec)(name).to_html()
        assert field.to_html() == html
        call: Any = {key: value for key, value in attrs.items() if key != "attrs"}
        assert Fields(values, {name: "No"})(name, **call).to_html() == html
        return html

    assert get_chosen(create("size", options=SIZES)) == ["m"]
    assert get_chosen(create("size", options=SIZES, type="radio")) == ["m"]
    assert create("size", options=["s", "m"]).count("<option") == 2
    assert "<textarea" in create("note", type="textarea")
    assert 'type="checkbox"' in create("ok", type="checkbox", label="I agree")

    old = FieldMeta(kind="select", attrs={"options": [{"value": "s", "label": "S"}]})
    new = FieldMeta(options=(text for text in ["S"]))
    assert old.format("x", "s").to_html() == new.format("x", "S").to_html().replace(
        'value="S"', 'value="s"'
    )
    assert replace(new, label="X").attrs == new.attrs


def test_call_wins_over_spec() -> None:
    field = Fields(Order(), spec=OrderAttrs)
    html = field("name", label="Name", maxlength=20, type="search").to_html()
    assert ">Name<" in html and 'maxlength="20"' in html and 'type="search"' in html
    assert isinstance(field("name", type="textarea"), TextAreaField)
    assert isinstance(field("size", type="radio"), ChoiceField)
    assert "Medium" in field("size", type="radio").to_html()
    assert "Large" in field("size", options={"l": "Large"}).to_html()
    # The metadata are shared by all forms
    assert 'maxlength="9"' in field("name").to_html()


def test_file_input_sets_the_encoding() -> None:
    form = Form(Fields()("photo", type="file"))
    assert 'enctype="multipart/form-data"' in form.to_html()


def test_hidden_field_is_only_the_input() -> None:
    """In a page with many small forms, the same ``id`` would be there many times."""
    expected = '<input value="-date" type="hidden" name="sort">'
    values = {"sort": "-date"}

    class SortForm(Attrs):
        sort: Annotated[str, FieldMeta(type="hidden")]

    spec: Any = SortForm
    errors = {"sort": "No"}
    for html in (
        Fields(values, errors)("sort", type="hidden").to_html(),
        Fields(values, errors)("sort", type="hidden", label="A").to_html(),
        Fields(values, spec=spec)("sort").to_html(),
        Fields(FormData(values), spec=spec)("sort").to_html(),
        create_fields(values, spec=spec)[0].to_html(),
        FieldMeta(type="hidden").format("sort", "-date").to_html(),
        InputField(value="-date", type="hidden", name="sort", required=True).to_html(),
    ):
        assert html == expected
    # Only with an ``id`` of its own, and other attributes stay
    html = Fields()("a", type="hidden", id="x", class_="own", form="other").to_html()
    assert 'id="x"' in html and 'class="own"' in html and 'form="other"' in html

    # Nobody sees an error at the field, so it is above the others
    message, field = create_fields(FormData(values), spec=spec, errors=errors)
    assert message.to_html() == '<p role="alert" class="form-error">sort: No</p>'
    assert field.to_html() == expected


def test_only_names_of_python_become_headings() -> None:
    texts = ["Wheelchair or pram", "wheelchair or pram", "in_stock", "VAT"]
    attrs: Any = {"options": [{"value": text} for text in texts]}
    metadata = FieldMeta(kind="select", attrs=attrs)
    html = metadata.format("a", "Another one")
    found = re.findall(r"<option[^>]*>([^<]*)<", html.to_html())
    assert found == ["Wheelchair or pram", "wheelchair or pram", "In Stock", "VAT"]
    radio = FieldMeta(kind="select", type="radio", attrs=attrs)
    assert "wheelchair or pram</label>" in radio.format("a", None).to_html()
    assert ">First name<" in Fields()("first_name").to_html()
    unlabeled = Fields()("is_active:id:1", type="checkbox", label=None).to_html()
    assert 'aria-label="Is active"' in unlabeled
    # The ones from a class are as in 1.6
    assert ">First Name<" in FieldMeta().format("first_name", "").to_html()
    assert ">E-mail or phone<" in Fields()("E-mail or phone").to_html()


def test_link_cannot_change_a_hidden_field() -> None:
    forged = {"plan": "forged", "sort": "-date"}
    for values in (forged, QueryParams(forged)):
        field = Fields(values)
        html = field("plan", type="hidden", value="free").to_html()
        assert 'value="free"' in html and "forged" not in html
        # Without a value in the call, it takes the one that was sent
        assert 'value="-date"' in field("sort", type="hidden").to_html()
        assert "value=" not in field("sort", type="hidden", value=None).to_html()
        # Nobody loses what they typed in the other fields
        assert 'value="forged"' in field("plan", value=None).to_html()
        assert 'value="forged"' in field("plan", value="free").to_html()


def get_options(html: str) -> list[tuple[str, str]]:
    """Get the attributes and the text of all options."""
    return re.findall(r"<option([^>]*)>(.*?)</option>", html)


@pytest.mark.parametrize(
    ("attrs", "text"),
    [({}, "–"), ({"placeholder": "Who goes there?"}, "Who goes there?")],
)
def test_an_empty_choice_has_a_text(attrs: Any, text: str) -> None:
    empty = (' value="" selected="selected"', text)
    for value in ("", None):
        field = Fields({"size": value})
        html = field("size", options=SIZES, **attrs).to_html()
        assert get_options(html)[0] == empty and html.count("<option") == 3
        html = field("size", options={"": "", **SIZES}, **attrs).to_html()
        assert get_options(html)[0] == empty and html.count("<option") == 3
        html = field("size", options={"": "Nobody", **SIZES}, **attrs).to_html()
        assert get_options(html)[0] == (empty[0], "Nobody")
        assert html.count("<option") == 3
    assert "placeholder" not in html


def test_a_placeholder_is_the_first_option_of_a_new_form() -> None:
    def create(value: Any, **attrs: Any) -> str:
        attrs = {"options": SIZES, "placeholder": "Size?", **attrs}
        return Fields(value)("size", **attrs).to_html()

    assert get_options(create(None))[0] == (' value=""', "Size?")
    assert submitted_data(create(None)) == {"size": ""}
    # A person can also take the choice back
    assert get_options(create({"size": "m"}))[0] == (' value=""', "Size?")
    assert submitted_data(create({"size": "m"})) == {"size": "m"}
    assert "Size?" not in create(None, multiple=True)
    assert "Size?" not in create(None, type="radio")
    assert 'aria-label="Size?"' in create(None, label=None)


@pytest.mark.parametrize("type_", [None, "radio"])
def test_a_choice_that_nobody_can_take(type_: Any) -> None:
    days: Any = [
        Option("Thursday", ", full", value="15", disabled=True),
        ("16", "Friday"),
        html_option(b("Saturday"), value="17"),
        "18",
    ]
    for values in ({}, {"day": "16"}):
        html = Fields(values)("day", options=days, type=type_).to_html()
        (full,) = re.findall(r"<[^>]*disabled=[^>]*>", html)
        assert 'value="15"' in full
        assert "Thursday, full" in html and "<b>Saturday</b>" in html
        assert get_chosen(html) == [*values.values()]
    # The options are shared by all requests
    assert days[0].to_html() == (
        '<option value="15" disabled="disabled">Thursday, full</option>'
    )


@pytest.mark.parametrize("type_", [None, "radio"])
def test_a_selected_option_is_only_the_default(type_: Any) -> None:
    options: Any = [("a", "A"), Option("B", value="b", selected=True)]
    for values, chosen in (({}, "b"), ({"x": "a"}, "a"), ({"x": "b"}, "b")):
        html = Fields(values)("x", options=options, type=type_).to_html()
        assert get_chosen(html) == [chosen]
    html = Fields({"x": None})("x", options=options, type=type_).to_html()
    assert get_chosen(html) == ([] if type_ else [""])


def test_a_value_of_an_option_can_be_its_text() -> None:
    html = Fields({"x": "S"})("x", options=[Option("S"), Option("M")]).to_html()
    assert get_options(html) == [
        (' value="S" selected="selected"', "S"),
        (' value="M"', "M"),
    ]


def test_groups_of_options() -> None:
    days: Any = {
        "": "Any day",
        "October": {"15": "Thursday", "16": t"{b('Friday')}"},
        "November": [("2", "Monday"), Option("Tuesday", value="3", disabled=True)],
    }
    html = Fields({"day": "16"})("day", options=days, label=None).to_html()
    assert html == (
        '<div class="short-field form-field">'
        '<select name="day" aria-label="Day" id="day">'
        '<option value="">Any day</option>'
        '<optgroup label="October"><option value="15">Thursday</option>'
        '<option value="16" selected="selected"><b>Friday</b></option></optgroup>'
        '<optgroup label="November"><option value="2">Monday</option>'
        '<option value="3" disabled="disabled">Tuesday</option></optgroup>'
        "</select></div>"
    )
    # A value that is no longer offered stays, and an empty one is not the first day
    del days[""]
    html = Fields({"day": "old"})("day", options=days).to_html()
    assert submitted_data(html) == {"day": "old"}
    html = Fields({"day": None})("day", options=days).to_html()
    assert submitted_data(html) == {"day": ""}
    with pytest.raises(TypeError, match="Only a select can have groups"):
        Fields()("day", options=days, type="radio").to_html()


def test_groups_and_choices_in_the_components() -> None:
    html = SelectField(optgroup(Option("A", value="a"), label="X"), name="x").to_html()
    assert '<optgroup label="X"><option value="a">A</option></optgroup>' in html
    choices: Any = [("a", "A"), Option("B", value="b", disabled=True)]
    html = ChoiceField(name="x", choices=choices, selected="a").to_html()
    assert get_chosen(html) == ["a"] and html.count("disabled=") == 1


def test_groups_in_metadata() -> None:
    class Spec(Attrs):
        day: Annotated[
            str,
            FieldMeta(options={"October": {"15": "Thursday"}}, error_message="Day?"),
        ]

    for values in ({"day": "15"}, FormData(day="15")):
        (field,) = create_fields(values, spec=Spec)
        assert "<optgroup" in field.to_html()
        assert get_chosen(field.to_html()) == ["15"]
    assert Parser(FormData(day="15"), Spec).validate() == {"day": "15"}


def test_short_fields() -> None:
    field = Fields({})
    long = "How many of you are coming to us?"
    groups: Any = {"Autumn": ["October", "November"], "Winter": ["December"]}
    for short in (
        *(field("x", type=x) for x in ("number", "date", "time", "month", "week")),
        field("x", options=["Any", "Some"], label=t"{b('How many')} are you, 1 or 2?"),
        field("x", options=groups),
    ):
        assert 'class="short-field form-field"' in short.to_html()
    options: Any = ["Any", "Monday 9 November, 3 places"]
    for other in (
        *(field("x", type=cast(Any, x)) for x in ("text", "search", "email", "tel")),
        *(field("x", type=cast(Any, x)) for x in ("checkbox", "textarea", "range")),
        field("x", type="number", label=long),
        field("x", options=["Any"], label=long),
        field("x", options=options),
        field("x", options=["Any"], multiple=True),
        field("x", options=["Any"], type="radio"),
    ):
        assert "short-field" not in other.to_html()


def test_short_fields_are_next_to_each_other_only_in_a_filter() -> None:
    css = format_styles(from_components(Form, theme=LightTheme()))
    [selector] = re.findall(r"([^\s{}][^{}]*) \{ flex: 1 1 calc", css)
    choice = Fields({})("x", type="number")
    html = {
        "get": Form(choice, method="get"),
        "grid": Form(Grid(choice), method="get"),
        "hero": Hero("Welcome", side=Card(Form(choice, method="post"))),
        "post": Form(choice, method="post"),
        "none": Form(choice),
    }
    found = {
        name: any(match(x, selector) for x in parse_html(form.to_html()).walk())
        for name, form in html.items()
    }
    assert [name for name in found if found[name]] == ["get", "grid", "hero"]
    old = format_styles(from_components(Form, theme=LightTheme(look="1.6")))
    assert "short-field" not in old


def test_kind_and_type_have_the_same_words() -> None:
    kinds: list[Any] = ["hidden", "email", "date", "textarea", "checkbox"]
    for kind in kinds:
        html = FieldMeta(kind=kind).format("a", None).to_html()
        assert html == FieldMeta(type=kind).format("a", None).to_html()
        assert html == Fields()("a", type=kind).to_html()
    options: Any = {"options": [{"value": "s", "label": "S"}]}
    for word, name in (("radio", ChoiceField), ("select", SelectField)):
        meta: Any = {"kind": word}, {"type": word}, {"kind": "select", "type": word}
        for given in meta:
            assert isinstance(FieldMeta(**given, options=["S"]).format("a", ""), name)
            assert isinstance(FieldMeta(**given, attrs=options).format("a", ""), name)

    class Spec(Attrs):
        size: Annotated[str, FieldMeta(kind="radio", label="How big?")]
        note: Annotated[str, FieldMeta(kind="textarea")]

    spec: Any = Spec
    field = Fields(spec=spec)
    # The class can leave the options to the call
    html = field("size", options=["S"]).to_html()
    assert "How big?" in html and 'type="radio"' in html
    assert isinstance(field("size", type="select", options=["S"]), SelectField)
    assert 'type="email"' in field("note", type="email").to_html()


def test_unknown_words_are_errors() -> None:
    wrong: Any = "foo"
    choices = "It can be .*'email'.*'week'"
    with pytest.raises(ValueError, match=f"FieldMeta got kind='foo'. {choices}"):
        FieldMeta(kind=wrong)
    with pytest.raises(ValueError, match=f"FieldMeta got type='foo'. {choices}"):
        FieldMeta(type=wrong)
    with pytest.raises(ValueError, match=f"The field 'q' got type='foo'. {choices}"):
        Fields()("q", type=wrong)
    create: Any = InputField
    for type_ in ("foo", "select", "textarea"):
        with pytest.raises(ValueError, match=f"InputField got type='{type_}'"):
            create(type=type_).to_html()
    # Browsers know both, and somebody can really want another one
    assert 'type="EMAIL"' in create(type="EMAIL").to_html()
    assert 'type="foo"' in create(attrs={"type": "foo"}).to_html()
    for nothing in (None, ""):
        assert "type" not in create(type=nothing).to_html()


def test_a_select_needs_options() -> None:
    field: Any = Fields({"size": "M"})
    assert field("size", type="select", options=["S", "M"]).to_html() == (
        field("size", options=["S", "M"]).to_html()
    )
    for type_ in ("select", "radio"):
        with pytest.raises(TypeError, match=f"'size' with type='{type_}' needs its op"):
            field("size", type=type_)
        assert "size" in field("size", type=type_, options=[]).to_html()
        for key in ("kind", "type"):
            meta: Any = {key: type_}
            if meta != {"kind": "select"}:
                with pytest.raises(TypeError, match="'a' with type=.* needs its opt"):
                    FieldMeta(**meta).format("a", "")
    # One of several that somebody writes by hand, which keeps its own value
    assert 'value="S" type="radio"' in field("size", type="radio", value="S").to_html()
