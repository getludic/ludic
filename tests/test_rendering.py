"""Tests of the fast paths of rendering, mostly that they escape what they should."""

import html
import random
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Annotated, Any, override

import pytest

from benchmarks.check_output import CustomHtml
from ludic.attrs import Attrs, GlobalAttrs
from ludic.base import BaseElement
from ludic.catalog.tables import ColumnMeta, TableRow
from ludic.compiler import compiled
from ludic.components import Blank, Block, Component
from ludic.format import _load_attrs_names, escape, format_element
from ludic.html import b, div, img, input, p, span, style
from ludic.styles.themes import DarkTheme, LightTheme, Theme, get_default_theme
from ludic.types import AnyChildren, Safe
from ludic.utils import get_spec_metadata

HOSTILE = """"><script>alert('&amp;')</script>"""
IN_TEXT = """"&gt;&lt;script&gt;alert('&amp;amp;')&lt;/script&gt;"""
IN_ATTR = """&quot;&gt;&lt;script&gt;alert('&amp;amp;')&lt;/script&gt;"""


class HostileInt(int):
    @override
    def __str__(self) -> str:
        return HOSTILE


class HostileStr(str):
    """A subclass of ``str`` which is not marked as safe."""


class HostileObject:
    @override
    def __str__(self) -> str:
        return HOSTILE


class Wrapper(Component[AnyChildren, GlobalAttrs]):
    classes = ["wrapper"]

    @override
    def render(self) -> div:
        return div(*self.children, **self.attrs)


class ThemeName(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> span:
        return span(self.theme.name)


def test_escape_is_the_same_as_in_the_standard_library() -> None:
    rng = random.Random(1)  # noqa: S311
    for _ in range(2000):
        text = "".join(rng.choices("ab&<>\"';#\0ž", k=rng.randrange(12)))
        assert escape(text) == html.escape(text, quote=False)


@pytest.mark.parametrize(
    "value", [HOSTILE, HostileStr(HOSTILE), HostileInt(1), HostileObject()]
)
@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (lambda value: p(value), "<p>{}</p>"),
        (lambda value: p(value, value), "<p>{0}{0}</p>"),
        (lambda value: p(t"{value}"), "<p>{}</p>"),
        (lambda value: p(b(value), "x"), "<p><b>{}</b>x</p>"),
        (lambda value: Blank(value), "{}"),
        (lambda value: Wrapper(value), '<div class="wrapper">{}</div>'),
    ],
)
def test_children_are_escaped(
    value: Any, build: Callable[[Any], BaseElement], expected: str
) -> None:
    assert build(value).to_html() == expected.format(IN_TEXT)


@pytest.mark.parametrize(
    "value", [HOSTILE, HostileStr(HOSTILE), HostileInt(1), HostileObject()]
)
@pytest.mark.parametrize(
    ("attrs", "expected"),
    [
        (lambda value: {"title": value}, 'title="{}"'),
        (lambda value: {"title": t"{value}"}, 'title="{}"'),
        (lambda value: {"classes": [value]}, 'class="{}"'),
        (lambda value: {"classes": [value, value]}, 'class="{0} {0}"'),
        (lambda value: {"class_": value, "classes": ["x"]}, 'class="{} x"'),
        (lambda value: {"style": {"color": value}}, 'style="color:{}"'),
        (lambda value: {"title": value, "alt": ""}, 'title="{}"'),
        (lambda value: {"not_declared": value}, 'not-declared="{}"'),
        (lambda value: {"dataset": {"x": value}}, 'data-x="{}"'),
        (lambda value: {"attrs": {"x_y": value}}, 'x_y="{}"'),
    ],
)
def test_attributes_are_escaped(
    value: Any, attrs: Callable[[Any], dict[str, Any]], expected: str
) -> None:
    expected = expected.format(IN_ATTR)
    assert div(**attrs(value)).to_html() == f"<div {expected}></div>"
    assert Block(**attrs(value)).to_html() == f"<div {expected}></div>"
    assert div(b(), **attrs(value)).to_html() == f"<div {expected}><b></b></div>"


def test_safe_attribute_cannot_end_the_value() -> None:
    assert div(title=Safe('<b>"')).to_html() == '<div title="<b>&quot;"></div>'


@pytest.mark.parametrize("name", ["a b", 'a"', "a>", "a=b", "a/b", "a<b", "a'"])
@pytest.mark.parametrize("other", [{}, {"id": "x"}, {"classes": ["x"]}])
def test_invalid_names_are_rejected(name: str, other: dict[str, Any]) -> None:
    attrs: dict[str, Any] = {**other, name: "x"}
    with pytest.raises(ValueError, match="Invalid character"):
        div(**attrs).to_html()


def test_empty_values() -> None:
    assert img(src="x", alt="").to_html() == '<img src="x" alt="">'
    assert div(id="", class_="").to_html() == "<div ></div>"
    assert div(hidden=False, hx_boost=False).to_html() == (
        '<div hx-boost="false"></div>'
    )
    assert input(type="text", value="").to_html() == '<input type="text">'
    assert input(type="radio", value="").to_html() == '<input type="radio" value="">'


def test_names_from_user_data_are_not_cached() -> None:
    count = len(_load_attrs_names())
    for index in range(10):
        attrs: dict[str, Any] = {f"user_{index}": "x"}
        assert div(**attrs).to_html() == f'<div user-{index}="x"></div>'
    assert len(_load_attrs_names()) == count


def test_own_to_html_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    class Mixin:
        def to_html(self) -> str:
            return "mixin"

    class WithMixin(Mixin, div):
        pass

    class Own(div):
        @override
        def to_html(self) -> str:
            return f"[{super().to_html()}]"

    page = div(WithMixin(), Own(p("x")), Wrapper(Own()))
    assert page.to_html() == (
        '<div>mixin[<div><p>x</p></div>]<div class="wrapper">[<div></div>]</div></div>'
    )

    monkeypatch.setattr(Wrapper, "to_html", lambda self: "patched")
    assert div(Wrapper()).to_html() == "<div>patched</div>"


def test_children_of_void_elements_are_not_rendered() -> None:
    children: Any = (b("x"), "y")
    assert div(img(*children), "z").to_html() == "<div><img>z</div>"


def test_classes_shared_with_a_nested_component() -> None:
    attrs: GlobalAttrs = {"classes": ["shared"]}
    assert div(Wrapper(**attrs), **attrs).to_html() == (
        '<div class="shared"><div class="shared wrapper"></div></div>'
    )
    assert attrs == {"classes": ["shared"]}


def test_rendering_does_not_change_the_list_of_classes() -> None:
    classes = ["shared"]
    wrapper = Wrapper("x", classes=classes)
    for _ in range(3):
        assert wrapper.to_html() == '<div class="shared wrapper">x</div>'
        assert Block(classes=classes).to_html() == '<div class="shared"></div>'
    assert classes == ["shared"]


class CustomAttributes(div):
    @override
    def _format_attributes(self, is_html: bool = False) -> str:
        return super()._format_attributes(is_html).replace('id="a"', 'id="b"')


@pytest.mark.parametrize("cls", [div, CustomHtml, CustomAttributes])
def test_rendering_does_not_change_a_stored_element(cls: type[div]) -> None:
    class Stored(Component[AnyChildren, GlobalAttrs]):
        classes = ["stored"]

        @override
        def render(self) -> BaseElement:
            return element

    element = cls("x", id="a")
    element.context["name"] = "value"
    expected = element.to_html().replace(">x", ' class="stored">x')
    for _ in range(3):
        assert Stored().to_html() == expected
        assert div(Stored()).to_html() == f"<div>{expected}</div>"
    assert element.attrs == {"id": "a"}


def test_rendering_copies_elements_with_slots() -> None:
    class WithSlots(div):
        __slots__ = ("text_before",)
        text_before: str

        @override
        def to_html(self) -> str:
            return self.text_before + super().to_html()

    class Page(Component[AnyChildren, GlobalAttrs]):
        classes = ["page"]

        @override
        def render(self) -> div:
            element = WithSlots()
            element.text_before = "before"
            return element

    assert Page().to_html() == 'before<div class="page"></div>'


def test_context_is_inherited() -> None:
    page = div(p(b(ThemeName()), "x"), Wrapper(ThemeName()), Blank(ThemeName()))
    assert "dark" not in page.to_html()
    assert DarkTheme().use(page).to_html().count("dark") == 3


def test_threads_can_share_elements() -> None:
    theme = DarkTheme()

    def render(shared: BaseElement) -> str:
        return theme.use(div(shared)).to_html()

    expected = "<div><p><span>dark</span>x</p></div>"
    with ThreadPoolExecutor(8) as pool:
        for _ in range(100):
            shared = p(ThemeName(), "x")
            assert set(pool.map(render, [shared] * 16)) == {expected}


class Inner(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> div:
        return div()


@pytest.mark.parametrize("classes", [[], ["card"]])
@pytest.mark.parametrize(
    ("result", "message"),
    [
        ("<b>", "'<b>', but it has to return an element. Return Blank(...)"),
        ([p("a"), p("b")], "a list, but"),
        ((p("a"), p("b")), "a tuple, but"),
        (None, "None, but"),
        (t"Hello {p('a')}", "a Template, but"),
        (div, "the class div, but it has to return an element. Write div(...)."),
        (Inner, "the class Inner, but it has to return an element. Write Inner(...)."),
    ],
)
def test_component_has_to_render_an_element(
    result: Any, message: str, classes: list[str]
) -> None:
    class Text(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> Any:
            return result

    Text.classes = classes
    with pytest.raises(TypeError) as info:
        div(Text()).to_html()
    assert str(info.value).startswith("Text.render() returned ")
    assert message in str(info.value)
    assert info.value.__notes__ == ["While rendering: Text"]


def test_error_of_an_element_is_not_changed() -> None:
    class Failing(div):
        @override
        def to_html(self) -> str:
            raise ValueError("broken")

    class Page(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> div:
            return Failing()

    with pytest.raises(ValueError, match="^broken"):
        Page().to_html()


def test_own_to_html_inherits_the_context() -> None:
    class ThemeTitle(div):
        @override
        def to_html(self) -> str:
            return div(title=self.context["theme"].name).to_html()

    class Page(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> div:
            return ThemeTitle()

    expected = '<div title="dark"></div>'
    assert DarkTheme().use(Page()).to_html() == expected
    assert DarkTheme().use(Blank(ThemeTitle())).to_html() == expected

    page = Page()
    page.context = {"theme": DarkTheme()}
    assert page.to_html() == expected


def test_format_element() -> None:
    assert format_element(HOSTILE) == IN_TEXT
    assert format_element(HostileStr(HOSTILE)) == IN_TEXT
    assert format_element(Safe("<b>")) == "<b>"
    assert format_element(b(HOSTILE)) == f"<b>{IN_TEXT}</b>"


def test_cached_styles_are_formatted_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", {})
    html = style.load(cache=True).to_html()
    monkeypatch.setattr("ludic.styles.collect.format_styles", None)
    assert style.load(cache=True).to_html() == html


def test_metadata_of_a_spec_are_not_shared_for_changes() -> None:
    class PersonAttrs(Attrs):
        name: Annotated[str, ColumnMeta(label="Name")]
        age: int

    metadata = get_spec_metadata(PersonAttrs, ColumnMeta)
    assert metadata == {"name": ColumnMeta(label="Name")}
    assert metadata is get_spec_metadata(PersonAttrs, ColumnMeta)
    with pytest.raises(TypeError):
        metadata["age"] = ColumnMeta()  # type: ignore[index]


class ContextText(Component[AnyChildren, GlobalAttrs]):
    classes = ["context"]

    @override
    def render(self) -> span:
        return span(self.theme.name, " ", str(self.context.get("user")))


class ContextTitle(div):
    @override
    def to_html(self) -> str:
        self.attrs["title"] = str(self.context.get("user"))
        return super().to_html()


ALONE = '<span class="context">light None</span>'
INHERITED = '<span class="context">dark alice</span>'


def get_page(*children: Any) -> div:
    page = DarkTheme().use(div(*children))
    page.context["user"] = "alice"
    return page


@pytest.mark.parametrize("wrapper", [Blank, Block, div, ContextTitle])
def test_inherited_context_does_not_stay_on_elements(wrapper: Any) -> None:
    text = ContextText()
    shared = wrapper(text, "x")
    first = shared.to_html()
    assert ALONE in first

    page = get_page(shared)
    for _ in range(2):
        assert INHERITED in page.to_html()
        assert shared.to_html() == div(shared).to_html()[5:-6] == first
    assert shared.context == text.context == {}
    assert page.context == {"theme": DarkTheme(), "user": "alice"}


def test_own_context_of_an_element_stays() -> None:
    text = ContextText()
    text.context["user"] = "bob"
    text.context["key"] = "value"
    assert INHERITED in get_page(text).to_html()
    assert text.context == {"user": "bob", "key": "value"}
    assert text.to_html() == '<span class="context">light bob</span>'


def test_context_does_not_stay_after_an_error() -> None:
    class Failing(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> div:
            raise ValueError(self.context["user"])

    failing = Failing()
    with pytest.raises(ValueError, match="alice"):
        get_page(failing).to_html()
    assert failing.context == {}


def test_context_can_be_replaced_while_rendering() -> None:
    class Replacing(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> span:
            self.context = {"user": "bob"}
            return span(str(self.context))

    replacing = Replacing()
    assert get_page(replacing).to_html() == "<div><span>{'user': 'bob'}</span></div>"
    assert replacing.context == {}


def test_threads_can_share_an_element_with_different_contexts() -> None:
    barrier = Barrier(2, timeout=10)

    class Waiting(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> span:
            barrier.wait()  # Both threads are rendering the element now
            return span(self.theme.name, " ", str(self.context["user"]))

    def render(theme: Theme, user: str, shared: BaseElement) -> str:
        page = theme.use(div(shared))
        page.context["user"] = user
        return page.to_html()

    with ThreadPoolExecutor(2) as pool:
        for shared in (Waiting(), div(b("x"), Waiting())):
            dark = pool.submit(render, DarkTheme(), "alice", shared)
            light = pool.submit(render, LightTheme(), "bob", shared)
            assert "<span>dark alice</span>" in dark.result()
            assert "<span>light bob</span>" in light.result()


class SetsContext(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> Any:
        self.context["user"] = "bob"
        return self.children[0] if self.children else ContextText()


class RendersSetsContext(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> SetsContext:
        return SetsContext(*self.children)


@pytest.mark.parametrize("cls", [SetsContext, RendersSetsContext])
def test_context_set_while_rendering_is_inherited(cls: Any) -> None:
    alone = '<span class="context">light bob</span>'
    inherited = '<span class="context">dark bob</span>'
    for get_children in (
        lambda: (),
        lambda: (div(ContextText()),),
        lambda: (Block(b("x"), ContextText()),),
        lambda: (Blank(ContextText()),),
    ):
        # Every page is new, because the first render is what matters
        assert alone in cls(*get_children()).to_html()
        assert alone in div(cls(*get_children()), "x").to_html()
        assert inherited in get_page(cls(*get_children())).to_html()


def test_context_set_while_rendering_is_not_inherited_by_siblings() -> None:
    assert div(SetsContext(), ContextText()).to_html() == (
        f'<div><span class="context">light bob</span>{ALONE}</div>'
    )


class SetsUser(Component[AnyChildren, GlobalAttrs]):
    """Sets the next value to its context, and nothing if there is None."""

    replace = False
    values: Iterator[Any]

    @override
    def render(self) -> div:
        if (user := next(self.values)) and self.replace:
            self.context = {"user": user}
        elif user:
            self.context["user"] = user
        return div(p(ContextText()))


class ReplacesUser(SetsUser):
    replace = True


class RendersOther(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> Any:
        return self.children[0]


@pytest.mark.parametrize("cls", [SetsUser, ReplacesUser])
@pytest.mark.parametrize("wrapper", [Blank, Block, div, RendersOther, ContextTitle])
def test_context_set_in_render_does_not_stay(cls: Any, wrapper: Any) -> None:
    component = cls()
    component.context["key"] = "own"
    for element, theme in (
        (component, get_default_theme().name),
        (wrapper(component), get_default_theme().name),
        (DarkTheme().use(div(wrapper(component))), "dark"),
    ):
        for render in (type(element).to_html, str, bytes, format_html):
            component.values = iter(["first", None, "third"])
            for user in ("first", None, "third"):
                expected = f'<span class="context">{theme} {user}</span>'
                assert expected in render_text(render, element)
                assert component.context == {"key": "own"}


def format_html(element: Any) -> str:
    return str(element.__html__())


def render_text(render: Any, element: Any) -> str:
    result = render(element)
    return result.decode() if isinstance(result, bytes) else str(result)


def test_context_of_the_caller_is_not_changed_by_render() -> None:
    component = SetsUser()
    component.context = context = {"user": "caller", "items": []}
    component.values = iter(["first", None])
    assert " first</span>" in component.to_html()
    assert " caller</span>" in component.to_html()
    assert component.context is context
    assert context == {"user": "caller", "items": []}


def test_values_in_the_context_are_not_copied() -> None:
    class Appends(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> div:
            self.context["items"].append("x")
            return div()

    component = Appends()
    component.context["items"] = items = ["a"]
    component.to_html()
    assert component.context["items"] is items
    assert items == ["a", "x"]


def test_context_set_in_render_does_not_stay_after_an_error() -> None:
    class Failing(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> div:
            assert "user" not in self.context
            self.context["user"] = "bob"
            raise ValueError("failed")

    failing = Failing()
    for element in (failing, div(failing)):
        for _ in range(2):
            with pytest.raises(ValueError, match="failed"):
                element.to_html()
            assert failing.context == {}


def test_context_set_in_own_to_html_does_not_stay() -> None:
    class SetsInHtml(div):
        @override
        def to_html(self) -> str:
            if user := next(values):
                self.context["user"] = user
            return super().to_html()

    element = SetsInHtml(ContextText())
    for outer in (element, div(element), Blank(element), RendersOther(element)):
        values = iter(["first", None])
        assert " first</span>" in str(outer)
        assert " None</span>" in str(outer)
        assert element.context == {}


@pytest.mark.parametrize("cls", [SetsUser, ReplacesUser])
def test_threads_set_different_context_in_one_component(cls: Any) -> None:
    barrier = Barrier(2, timeout=10)
    local = threading.local()

    class Waiting(cls):
        @property
        def values(self) -> Iterator[Any]:
            yield local.user

        @override
        def render(self) -> Any:
            result = super().render()
            barrier.wait()  # Both threads have set their value now
            assert self.context["user"] == local.user
            return result

    def render(element: BaseElement, user: str) -> str:
        local.user = user
        return element.to_html()

    shared = Waiting()
    with ThreadPoolExecutor(2) as pool:
        for element in (shared, div(shared)):
            first = pool.submit(render, element, "first")
            second = pool.submit(render, element, "second")
            assert " first</span>" in first.result()
            assert " second</span>" in second.result()
    assert shared.context == {}


def test_render_can_return_any_object_with_to_html() -> None:
    class Html:
        def to_html(self) -> str:
            return "<b>"

    class Page(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> Any:
            return Html()

    assert div(Page()).to_html() == "<div><b></div>"


def test_none_renders_nothing() -> None:
    def rows(name: Any, phone: Any) -> div:
        return div(b("a"), name, p(phone), t" {phone}", None, id=name or "x")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]

    for row in (rows, compiled(rows)):
        assert row(None, None).to_html() == '<div id="x"><b>a</b><p></p> </div>'
        assert row("<", None).to_html() == ('<div id="&lt;"><b>a</b>&lt;<p></p> </div>')
        assert row(None, "None").to_html() == (
            '<div id="x"><b>a</b><p>None</p> None</div>'
        )
        assert row(None, None).children[1] is None

    anything: Any = p
    assert Blank(anything(None)).to_html() == "<p></p>"
    assert anything(None, "a", None).text == "a"
    assert anything(None, "a").to_string(pretty=False) == "<p>a</p>"
    assert anything(None).to_string() == "<p />"
    # Conversions and attributes are texts, as in an f-string.
    assert p(t"{None!s}", title=t"{None}").to_html() == '<p title="None">None</p>'


def test_none_keeps_the_positions_of_children() -> None:
    row: Any = TableRow
    assert row("Ann", None, 5).children == ("Ann", None, 5)
    html = row("Ann", None, 5).to_html()
    assert html == "<tr><td>Ann</td><td></td><td>5</td></tr>"
