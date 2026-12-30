"""Tests of the warnings about unknown attributes."""

import os
import subprocess
import sys
import warnings
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path
from pkgutil import walk_packages
from typing import Any, NotRequired, TypeVar, Unpack, override

import pytest
from typing_extensions import TypedDict

import ludic.checks
import ludic.html as h
from ludic import Attrs, Block, Component, ComponentStrict, GlobalAttrs, compiled
from ludic.base import BaseElement
from ludic.catalog import cards
from ludic.catalog.buttons import Button, ButtonLink, ButtonPrimary
from ludic.catalog.forms import Fields, Form, SelectField, TextAreaField
from ludic.catalog.layouts import Band, Box, Hero
from ludic.catalog.messages import Message, Title
from ludic.catalog.typography import Link
from ludic.checks import (
    _ARIA_NAMES,
    AccessibilityWarning,
    ChildWarning,
    LudicWarning,
    StyleWarning,
    UnknownAttributeWarning,
    _get_known,
    check_attributes,
)
from ludic.elements import Element
from ludic.types import AnyChildren, TAttrs
from ludic.web import LudicApp


class BadgeAttrs(Attrs):
    state: str
    since: NotRequired[str]


class Badge(Component[AnyChildren, BadgeAttrs]):
    @override
    def render(self) -> h.span:
        return h.span(self.attrs["state"], title=self.attrs.get("since", ""))


class CardAttrs(GlobalAttrs, total=False):
    tone: str


class Card(Component[AnyChildren, CardAttrs]):
    @override
    def render(self) -> h.div:
        return h.div(*self.children, **self.attrs)  # type: ignore[misc]


class ClassesAttrs(Attrs, total=False):
    classes: list[str]


class OnlyClasses(Component[AnyChildren, ClassesAttrs]):
    @override
    def render(self) -> h.div:
        return h.div(*self.children, **self.attrs)


class HandWritten(Component[AnyChildren, BadgeAttrs]):
    def __init__(self, *children: AnyChildren, **attrs: Unpack[CardAttrs]) -> None:
        super().__init__(*children, state="late", internal=1, **attrs)

    @override
    def render(self) -> h.span:
        return h.span(self.attrs["state"])


class Nested(Component[AnyChildren, BadgeAttrs]):
    def __init__(self) -> None:
        super().__init__(mistakes.div(clas="x"), state="late")

    @override
    def render(self) -> h.p:
        return h.p(*self.children)


class Base(Component[AnyChildren, TAttrs]):
    @override
    def render(self) -> h.b:
        return h.b()


class Indirect(Base[BadgeAttrs]):
    pass


T = TypeVar("T", bound=AnyChildren)


class Swapped(Component[T, TAttrs]):
    @override
    def render(self) -> h.b:
        return h.b()


class Two(Swapped[str, BadgeAttrs]):
    pass


class First[A: Attrs, B: AnyChildren](Component[B, A]):
    @override
    def render(self) -> h.b:
        return h.b()


class FirstBadge(First[BadgeAttrs, str]):
    pass


class Strict(ComponentStrict[str, int, BadgeAttrs]):
    @override
    def render(self) -> h.b:
        return h.b()


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def get_env() -> dict[str, str]:
    """Get the environment of a program that does not run in pytest."""
    return {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}


def get_messages(function: Callable[[], object]) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("default")
        function()
    assert all(item.category is UnknownAttributeWarning for item in caught)
    assert all(item.filename == __file__ for item in caught)
    return [str(item.message) for item in caught]


def test_place_of_the_mistake() -> None:
    line = sys._getframe().f_lineno + 2
    with pytest.warns(UnknownAttributeWarning) as caught:
        Badge(state="late", sicne="now")  # type: ignore[call-arg]
    assert (caught[0].filename, caught[0].lineno) == (__file__, line)
    assert str(caught[0].message) == (
        "Badge got an unknown attribute 'sicne'. Did you mean 'since'?"
    )


mistakes: Any = h  # Type checkers would report the mistakes
this: Any = sys.modules[__name__]
any_badge: Any = Badge
any_card: Any = Card
any_link: Any = Link
any_box: Any = Box
any_button: Any = Button
any_classes: Any = OnlyClasses
any_select_field: Any = SelectField
any_text_area_field: Any = TextAreaField


@pytest.mark.parametrize(
    ("create", "name", "match"),
    [
        (lambda: mistakes.div(clas="x"), "clas", "class_"),
        (lambda: mistakes.div(cls="x"), "cls", "class_"),
        (lambda: mistakes.div(clases=["x"]), "clases", "classes"),
        (lambda: mistakes.button(hx_pst="/"), "hx_pst", "hx_post"),
        (lambda: mistakes.a(herf="/"), "herf", "href"),
        (lambda: any_badge(state="x", colour="y"), "colour", None),
        (lambda: any_badge(state="x", id="y"), "id", None),
        (lambda: any_card(tnoe="x"), "tnoe", "tone"),
        (lambda: any_card(colour="x"), "colour", None),
        (lambda: any_card(tones="x", **{}), "tones", "tone"),
        (lambda: this.Indirect(state="x", sinc="y"), "sinc", "since"),
        (lambda: this.Two(state="x", sinc="y"), "sinc", "since"),
        (lambda: this.FirstBadge(state="x", sinc="y"), "sinc", "since"),
        (lambda: this.Strict("a", 1, state="x", sinc="y"), "sinc", "since"),
        (lambda: this.HandWritten(tine="x"), "tine", "tone"),
        (lambda: Nested(), "clas", "class_"),
        (lambda: mistakes.p(t"Hi {mistakes.b('x', titel='y')}"), "titel", "title"),
    ],
)
def test_mistakes(create: Callable[[], object], name: str, match: str | None) -> None:
    (message,) = get_messages(create)
    assert f"got an unknown attribute {name!r}." in message
    assert message.endswith(f" Did you mean {match!r}?" if match else ".")


@pytest.mark.parametrize(
    ("create", "message"),
    [
        (
            lambda: mistakes.div(aria_labeledby="x"),
            "div got an unknown attribute 'aria_labeledby'. "
            "Did you mean 'aria_labelledby'?",
        ),
        (
            lambda: mistakes.div(**{"aria-descibedby": "x"}),
            "div got an unknown attribute 'aria-descibedby'. "
            "Did you mean 'aria_describedby'?",
        ),
        (
            lambda: mistakes.div(aria_foo="x"),
            "div got an unknown attribute 'aria_foo'.",
        ),
        (
            lambda: any_card(aria_expandd="true"),
            "Card got an unknown attribute 'aria_expandd'. "
            "Did you mean 'aria_expanded'?",
        ),
        (
            lambda: mistakes.label("x", html_for="y"),
            "label got an unknown attribute 'html_for'. Did you mean 'for_'?",
        ),
        (
            lambda: mistakes.output("x", htmlFor="y"),
            "output got an unknown attribute 'htmlFor'. Did you mean 'for_'?",
        ),
        (
            lambda: mistakes.p(text="x"),
            "p got an unknown attribute 'text'. "
            "Children are positional arguments, not attributes.",
        ),
        (
            lambda: any_card(children=["x"]),
            "Card got an unknown attribute 'children'. "
            "Children are positional arguments, not attributes.",
        ),
        (
            lambda: mistakes.textarea(value="x"),
            "textarea got an unknown attribute 'value'. "
            "Its text is a child: textarea('text').",
        ),
        (
            lambda: any_link("x", href="/"),
            "Link got an unknown attribute 'href'. Did you mean 'to'?",
        ),
        (
            lambda: any_button("x", href="/"),
            "Button got an unknown attribute 'href'. Use ButtonLink.",
        ),
        (
            lambda: any_button("x", to="/"),
            "Button got an unknown attribute 'to'. Use ButtonLink.",
        ),
        (
            lambda: any_box("x", kind="primary"),
            "Box got an unknown attribute 'kind'. It has no color of its own, but for "
            "example Card and Band do.",
        ),
        (
            lambda: any_classes(class_="x"),
            "OnlyClasses got an unknown attribute 'class_'. Write classes=[...].",
        ),
        (
            lambda: mistakes.select(value="x"),
            "select got an unknown attribute 'value'. "
            "Use selected=True on one of its options.",
        ),
        (
            lambda: any_text_area_field(name="x", value="x"),
            "TextAreaField got an unknown attribute 'value'. "
            "Its text is a child: TextAreaField('text').",
        ),
        (
            lambda: any_select_field(name="x", value="x"),
            "SelectField got an unknown attribute 'value'. "
            "Use selected=True on one of its options.",
        ),
    ],
)
def test_names_of_other_libraries(create: Callable[[], object], message: str) -> None:
    assert get_messages(create) == [message]


@pytest.mark.parametrize(
    ("create", "name", "match"),
    [
        (lambda: mistakes.div(hx_onclick="x"), "hx_onclick", "hx_on_click"),
        (lambda: any_card(hx_onclick="x"), "hx_onclick", "hx_on_click"),
        (
            lambda: mistakes.div(hx_on__afterRequest="x"),
            "hx_on__afterRequest",
            "hx_on__after_request",
        ),
        (
            lambda: mistakes.div(hx_on_htmx_afterOnLoad="x"),
            "hx_on_htmx_afterOnLoad",
            "hx_on_htmx_after_on_load",
        ),
        (lambda: h.div(attrs={"hx-onclick": "x"}), "hx-onclick", "hx-on:click"),
        (
            lambda: h.div(attrs={"hx-on::afterRequest": "x"}),
            "hx-on::afterRequest",
            "hx-on::after-request",
        ),
        (
            lambda: h.div(attrs={"id": "x", "hx-on:htmx:afterRequest": "x"}),
            "hx-on:htmx:afterRequest",
            "hx-on:htmx:after-request",
        ),
    ],
)
def test_events_that_htmx_never_runs(
    create: Callable[[], object], name: str, match: str
) -> None:
    (message,) = get_messages(create)
    assert message.endswith(
        f" got an unknown attribute {name!r}. Did you mean {match!r}?"
    )


def test_attributes_of_fields() -> None:
    field: Any = Fields({"a": "x"})
    known = "InputField got an unknown attribute"
    assert get_messages(lambda: field("a", hint="x")) == [f"{known} 'hint'."]
    assert get_messages(lambda: field("a", type="email", requierd=True)) == [
        f"{known} 'requierd'. Did you mean 'required'?"
    ]

    def create(name: str, **attrs: Any) -> object:
        return field(name, **attrs)  # Checked where the names are written

    def create_all() -> None:
        """Fields can have all of these."""
        field("a", label="A", value="x", error="No", placeholder="x", hx_get="/")
        field("a", type="checkbox", checked=True, attrs={"hint": "x"})
        field("a", type="textarea", value="x", rows=4)
        field("a", type="hidden", value="x")
        for type_ in ("select", "radio"):
            field("a", type=type_, options=["x"], value="x", placeholder="x")
            field("a", type=type_, options=["x"], required=True, label=None)
        create("a", hint="x")

    assert get_messages(create_all) == []
    check_attributes(False)
    assert get_messages(lambda: field("a", hint="x")) == []


def test_title_is_no_heading() -> None:
    first = {Band: "h2", Hero: "h1", cards.Card: "h2", Message: "Title"}
    for cls, heading in first.items():
        name = cls.__name__
        assert get_messages(lambda cls=cls: cls("x", title="Hello")) == [  # type: ignore[misc]
            f"{name}(title=...) is only a tooltip. Write a heading as "
            f"{name}({heading}('...'), ...), or attrs={{'title': ...}} for a tooltip."
        ]

    class OwnCard(cards.Card):
        pass

    def create_all() -> None:
        html = cards.Card("x", attrs={"title": "Hello"}).to_html()
        assert 'title="Hello"' in html
        cards.Card("x", title=None)
        Message(Title("Hello"), "x")
        OwnCard("x", title="Hello")
        Box("x", title="Hello")

    assert get_messages(create_all) == []


def test_all_names_of_wai_aria() -> None:
    names = """
        activedescendant atomic autocomplete braillelabel brailleroledescription busy
        checked colcount
        colindex colindextext colspan controls current describedby description details
        disabled dropeffect errormessage expanded flowto grabbed haspopup hidden invalid
        keyshortcuts label labelledby level live modal multiline multiselectable
        orientation owns placeholder posinset pressed readonly relevant required
        roledescription rowcount rowindex rowindextext rowspan selected setsize sort
        valuemax valuemin valuenow valuetext
    """
    attrs: dict[str, Any] = {f"aria_{name}": "x" for name in names.split()}
    assert get_messages(lambda: h.div(**attrs)) == []
    assert _ARIA_NAMES == {
        *(name.replace("_", "-") for name in attrs),
        "aria-actions",
    }


class ViewerAttrs(Attrs):
    url: str


class Viewer(Element[AnyChildren, ViewerAttrs]):
    html_name = "model-viewer"


class Untyped(Component[Any, Any]):
    @override
    def render(self) -> h.b:
        return h.b()


class AnyInit(Component[AnyChildren, BadgeAttrs]):
    def __init__(self, *children: Any, **attrs: Any) -> None:
        super().__init__(*children, **attrs)

    @override
    def render(self) -> h.b:
        return h.b()


class Annotated(Component[AnyChildren, BadgeAttrs]):
    attrs: Any

    @override
    def render(self) -> h.b:
        return h.b()


typed_dict: Any = TypedDict
OpenAttrs: Any = typed_dict("OpenAttrs", {"state": str}, extra_items=str)


class ChildOfOpenAttrs(OpenAttrs):
    pass


class Open(Component[AnyChildren, ChildOfOpenAttrs]):  # ty: ignore[invalid-type-arguments]
    @override
    def render(self) -> h.b:
        return h.b()


class Unresolved(Component[AnyChildren, BadgeAttrs]):
    def __init__(self, **attrs: Unpack[Missing]) -> None:  # type: ignore # noqa: F821
        super().__init__(**attrs)

    @override
    def render(self) -> h.b:
        return h.b()


DATA: dict[str, Any] = {"state": "x", "active": True}


class Outer(Component[AnyChildren, BadgeAttrs]):
    @override
    def render(self) -> BaseElement:
        assert self.attrs.get("sicne")
        return h.div(any_badge(**self.attrs), any_card(**self.attrs))


@pytest.mark.parametrize(
    "create",
    [
        lambda: mistakes.div(
            data_x=1, aria_description="x", hx_on_click="x", x_on="y", _="z"
        ),
        lambda: mistakes.div(attrs={"clas": "x"}, dataset={"clas": "x"}),
        lambda: mistakes.div(attrs={"hx-on:click": "x", "hx-on::after-swap": "y"}),
        lambda: mistakes.div(hx_on_Click="x", hx_on__after_request="y", attrs=None),
        lambda: mistakes.div(**{"aria-braillelabel": "x"}, aria_grabbed="true"),
        lambda: mistakes.label(for_="x"),
        lambda: mistakes.button("x", value="y"),
        lambda: mistakes.img(text="x"),
        lambda: mistakes.a(h="x", hr="y"),
        lambda: mistakes.div(foo="x", itemprop="y", hx_vars="z", onclick="w"),
        lambda: mistakes.label(**{"for": "x", "class": "y", "hx-get": "/"}),
        lambda: mistakes.svg(viewBox="0 0 1 1"),
        lambda: any_card(href="/", hx_status="x", onplay="y", itemprop="z", _="w"),
        lambda: this.Viewer(url="/", ulr="/"),
        lambda: this.Untyped(foo=1),
        lambda: this.AnyInit(state="x", sicne="y"),
        lambda: this.Annotated(state="x", sicne="y"),
        lambda: this.Open(state="x", sicne="y"),
        lambda: this.Unresolved(state="x", sicne="y"),
        lambda: Badge(**DATA),
        lambda: ButtonPrimary("x", hx_get="/").to_html(),
    ],
)
def test_what_can_be_right(create: Callable[[], object]) -> None:
    assert get_messages(create) == []


def test_one_parent_of_all_warnings() -> None:
    for cls in (UnknownAttributeWarning, AccessibilityWarning, ChildWarning):
        assert issubclass(cls, LudicWarning)


def test_attributes_passed_on_are_reported_once() -> None:
    def render() -> str:
        outer: Any = Outer
        return str(outer(state="x", sicne="y").to_html())

    (message,) = get_messages(render)
    assert message.startswith("Outer got")


def test_every_element_and_catalog_component_is_known() -> None:
    for name in dir(h):
        cls = getattr(h, name)
        if isinstance(cls, type) and issubclass(cls, BaseElement) and cls.html_name:
            assert _get_known(cls) is not None, name
    assert "class_" in (_get_known(Block) or ())
    assert "class_" in (_get_known(ButtonPrimary) or ())


def test_loop_and_threads() -> None:
    def create(index: int) -> object:
        return mistakes.div(clas=index)

    def run() -> None:
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(create, range(1000)))

    assert len(get_messages(run)) == 1


def test_error() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", UnknownAttributeWarning)
        for _ in range(2):
            with pytest.raises(UnknownAttributeWarning, match="'clas'"):
                mistakes.div(clas="x")


def test_compiled() -> None:
    def row(name: str) -> h.tr:
        return h.tr(
            h.td(name),
            h.td("x", clas="y"),  # type: ignore[call-arg]
        )

    line = row.__code__.co_firstlineno + 3
    # The mistake waits until the checks are turned on.
    check_attributes(False)
    assert get_messages(lambda: compiled(row)("a").to_html()) == []
    with pytest.warns(UnknownAttributeWarning, match="td .* 'class_'") as caught:
        check_attributes()
    assert [(item.filename, item.lineno) for item in caught] == [(__file__, line)]
    assert get_messages(lambda: [row(str(i)).to_html() for i in range(9)]) == []


def test_compiled_when_the_checks_are_on() -> None:
    def row(name: str) -> h.tr:
        return h.tr(h.td(name, clas="y"), h.td("x"))  # type: ignore[call-arg]

    assert len(get_messages(lambda: compiled(row))) == 1


def test_html_is_the_same_and_off_changes_nothing() -> None:
    def render() -> str:
        return str(mistakes.div(any_card("x", clas="y"), clas="z").to_html())

    with pytest.warns(UnknownAttributeWarning):
        expected = render()
    check_attributes(False)
    assert BaseElement._init_element.__module__ == "ludic.base"
    assert get_messages(lambda: render() == expected or pytest.fail()) == []


def test_ludic_app() -> None:
    check_attributes(False)
    LudicApp()
    assert get_messages(lambda: mistakes.div(clas="x")) == []
    LudicApp(debug=True)
    assert len(get_messages(lambda: mistakes.div(clas="x"))) == 1


@pytest.mark.parametrize(
    ("options", "env"),
    [([], {}), (["-X", "dev"], {}), ([], {"PYTEST_VERSION": "9.0"})],
)
def test_development_mode(options: list[str], env: dict[str, str]) -> None:
    code = "from ludic.html import div; print(div(clas='x').to_html())"
    result = subprocess.run(  # noqa: S603
        [sys.executable, *options, "-c", code],
        capture_output=True,
        text=True,
        env=get_env() | env,
    )
    assert result.stdout == '<div clas="x"></div>\n'
    assert ("UnknownAttributeWarning" in result.stderr) is bool(options or env)


@pytest.mark.parametrize(
    ("filters", "result"),
    [
        ([], "1 passed, 1 warning"),
        (["error"], "1 failed"),
        (["error", "ignore::ludic.checks.LudicWarning"], "1 passed in"),
    ],
)
def test_on_in_pytest(tmp_path: Path, filters: list[str], result: str) -> None:
    (tmp_path / "test_page.py").write_text(
        "from ludic.html import div\n\ndef test_page():\n    div(clas='x')\n"
    )
    config = "[pytest]\nfilterwarnings =\n" + "".join(f"    {f}\n" for f in filters)
    (tmp_path / "pytest.ini").write_text(config)
    process = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", tmp_path],
        capture_output=True,
        text=True,
        env=get_env(),
        cwd=tmp_path,
    )
    assert result in process.stdout
    assert ("Did you mean 'class_'?" in process.stdout) is ("passed in" not in result)


def test_all_warnings_are_in_one_module() -> None:
    """So ``ignore::ludic.checks.ChildWarning`` works in the settings of pytest."""
    for module in walk_packages(ludic.__path__, "ludic."):
        if module.name != "ludic.mypy_plugin":  # Only mypy can import it
            import_module(module.name)

    found: set[type[LudicWarning]] = set()
    parents: list[type[LudicWarning]] = [LudicWarning]
    while parents:
        children = parents.pop().__subclasses__()
        parents += children
        found |= {cls for cls in children if cls.__module__.startswith("ludic.")}
    assert ChildWarning in found
    for cls in found:
        assert getattr(ludic.checks, cls.__name__, None) is cls
        assert cls.__module__ == "ludic.checks"
        is_old = cls is ludic.checks.PathParameterWarning  # Nothing gives it any more
        assert is_old or f"``{cls.__name__}``" in str(check_attributes.__doc__)


def test_empty_address() -> None:
    def get(create: Any) -> list[str]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            create().to_html()
        assert all(item.filename == __file__ for item in caught)
        return [str(item.message) for item in caught]

    create_div: Any = h.div
    end = ", which is left out. Write the path of the page, or None for nothing."
    for name in ("hx_get", "hx_post", "hx_put", "hx_patch", "hx_delete"):
        attrs: Any = {name: ""}
        assert get(lambda attrs=attrs: h.div(**attrs)) == [f"div got {name}=''{end}"]
        for value in (None, "/", "#", "?"):
            assert get(lambda name=name, x=value: create_div(**{name: x})) == []
    assert get(lambda: h.a("Home", href="")) == [f"a got href=''{end}"]
    assert get(lambda: Form(hx_post="")) == [f"Form got hx_post=''{end}"]
    # Python shows the same message for the same line only once
    found = {*get(lambda: ButtonLink("x", to=""))}
    assert found == {f"ButtonLink got href=''{end}"}
    assert get(lambda: h.div(id="", hx_vals="", class_="")) == []
    assert get(lambda: h.a("Home", href=None)) == []
    assert get(lambda: h.link(rel="stylesheet", href="")) == []


def test_kinds_of_bands_are_known() -> None:
    assert get_messages(lambda: Hero(Band("x", kind="primary"), kind="danger")) == []


def get_picture(parent: Any = h.a, **values: Any) -> Any:
    """Create a new class, because every class is reported only once."""
    styles = h.style.use({".picture": {"display": "block"}})
    values = values or {"classes": ["picture"], "styles": styles}
    return type("Picture", (parent,), {"__module__": __name__, **values})


def get_style_warnings(function: Callable[[], object]) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        function()
    assert all(item.category is StyleWarning for item in caught)
    return [str(item.message) for item in caught]


def test_styles_of_an_element() -> None:
    line = sys._getframe().f_lineno + 2

    class Picture(h.a):
        classes = ["picture"]
        styles = h.style.use({".picture": {"display": "block"}})

    with pytest.warns(StyleWarning) as caught:
        assert Picture("x").to_html() == "<a>x</a>"
    assert [(item.filename, item.lineno) for item in caught] == [(__file__, line)]
    assert str(caught[0].message) == (
        "Picture is an element and not a component, so its classes and styles do "
        "nothing. Write a Component whose render() returns a(...). If a class is "
        "enough, write class_= where the element is used."
    )
    assert not get_style_warnings(lambda: Picture("x"))


@pytest.mark.parametrize(
    ("parent", "values", "text"),
    [
        (h.a, {"classes": ["x"]}, "its classes do nothing"),
        (h.a, {"styles": {".x": {"color": "red"}}}, "its styles do nothing"),
        (Element, {"html_name": "x-y", "classes": ["x"]}, "returns Picture(...)"),
    ],
)
def test_one_of_them_in_an_element(parent: Any, values: Any, text: str) -> None:
    (message,) = get_style_warnings(get_picture(parent, **values))
    assert text in message


def test_styles_of_a_parent_are_reported_once() -> None:
    picture = get_picture()
    small, large = (type(name, (picture,), {}) for name in ("Small", "Large"))
    (message,) = get_style_warnings(lambda: (small(), large(), picture()))
    assert message.startswith("Picture is an element")


def test_styles_that_can_be_used_are_silent() -> None:
    class Photo(Component[AnyChildren, GlobalAttrs]):
        classes = ["photo"]
        styles = h.style.use({".photo": {"display": "block"}})

        @override
        def render(self) -> h.a:
            return h.a(*self.children)

    class Own(h.a):
        @override
        def to_html(self) -> str:
            return f"<a class={' '.join(getattr(self, 'classes', []))}></a>"

    collected = get_picture()
    h.style.from_components(collected).to_html()
    assert not get_style_warnings(lambda: Photo("x").to_html())
    assert not get_style_warnings(get_picture(Photo))
    assert not get_style_warnings(get_picture(Own))
    assert not get_style_warnings(lambda: get_picture()(class_="picture"))
    assert not get_style_warnings(collected)


def test_styles_of_an_element_without_checks() -> None:
    picture = get_picture()
    check_attributes(False)
    assert not get_style_warnings(picture)
    check_attributes()
    assert len(get_style_warnings(picture)) == 1
