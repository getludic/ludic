from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any, override

import pytest

from ludic.attrs import Attrs, GlobalAttrs, NoAttrs
from ludic.base import BaseElement, call_with_context
from ludic.catalog.buttons import Button
from ludic.components import Blank, Block, Component
from ludic.html import b, div, span
from ludic.styles.themes import DarkTheme, LightTheme, Theme, get_default_theme
from ludic.types import AnyChildren, NoChildren


class ClassesComponentAttrs(Attrs):
    class_: str


class ClassesComponent(Component[AnyChildren, ClassesComponentAttrs]):
    classes = ["class-a"]

    @override
    def render(self) -> div:
        return div(*self.children, classes=["class-b"], **self.attrs)


def test_component_classes() -> None:
    assert ClassesComponent(
        div("content", class_="class-f"), class_="class-c class-d"
    ).to_html() == (
        '<div class="class-b class-a class-c class-d">'
            '<div class="class-f">content</div>'
        '</div>'
    )  # fmt: skip


class Broken(Component[NoChildren, NoAttrs]):
    @override
    def render(self) -> div:
        raise ValueError("broken component")


class BrokenWithNote(Component[NoChildren, NoAttrs]):
    @override
    def render(self) -> div:
        error = ValueError("broken component")
        error.add_note("a note from the application")
        raise error


class Wrapper(Component[AnyChildren, NoAttrs]):
    @override
    def render(self) -> div:
        return div(*self.children)


class Layout(Component[AnyChildren, NoAttrs]):
    @override
    def render(self) -> Wrapper:
        return Wrapper(span(*self.children))


def test_render_error_notes_component_path() -> None:
    with pytest.raises(ValueError, match="broken component") as exc_info:
        Layout(Broken()).to_html()

    assert exc_info.value.__notes__ == ["While rendering: Layout > Wrapper > Broken"]


def test_render_error_keeps_other_notes() -> None:
    with pytest.raises(ValueError) as exc_info:
        Wrapper(BrokenWithNote()).to_html()

    assert exc_info.value.__notes__ == [
        "a note from the application",
        "While rendering: Wrapper > BrokenWithNote",
    ]


def test_render_error_in_element_notes_component_path() -> None:
    invalid: Any = {"on click": "x"}

    with pytest.raises(ValueError, match="attribute name") as exc_info:
        Wrapper(div("content", attrs=invalid)).to_html()

    assert exc_info.value.__notes__ == ["While rendering: Wrapper"]


def test_render_without_error_adds_no_note() -> None:
    assert Layout("content").to_html() == "<div><span>content</span></div>"


class Stored(Component[AnyChildren, NoAttrs]):
    classes = ["stored"]

    @override
    def render(self) -> Any:
        return self.children[0]


def test_rendering_does_not_change_the_list_of_classes() -> None:
    classes = ["shared"]
    button = Button("x", classes=classes)
    for _ in range(3):
        assert button.to_html() == '<button class="shared btn">x</button>'
        assert div(classes=classes).to_html() == '<div class="shared"></div>'
    assert classes == ["shared"]


def test_classes_shared_with_a_nested_component() -> None:
    classes = ["shared"]
    assert div(Button("x", classes=classes), classes=classes).to_html() == (
        '<div class="shared"><button class="shared btn">x</button></div>'
    )


class CustomHtml(div):
    @override
    def to_html(self) -> str:
        return super().to_html()


class CustomAttributes(div):
    @override
    def _format_attributes(self, is_html: bool = False, attrs: Any = None) -> str:
        return super()._format_attributes(is_html, attrs)


@pytest.mark.parametrize("cls", [div, CustomHtml, CustomAttributes])
def test_rendering_does_not_change_a_stored_element(cls: type[div]) -> None:
    element = cls("x", id="a")
    for _ in range(3):
        assert Stored(element).to_html() == '<div id="a" class="stored">x</div>'
    assert element.to_html() == '<div id="a">x</div>'
    assert element.attrs == {"id": "a"}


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
    assert f'<span class="context">{get_default_theme().name} None</span>' in first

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
    name = get_default_theme().name
    assert text.to_html() == f'<span class="context">{name} bob</span>'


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
    def render(self) -> ContextText:
        self.context["user"] = "bob"
        return ContextText()


class RendersSetsContext(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> SetsContext:
        return SetsContext()


def test_context_set_while_rendering_is_inherited() -> None:
    for page in (SetsContext(), RendersSetsContext()):
        assert " bob</span>" in page.to_html()
        assert "dark bob</span>" in get_page(page).to_html()


def test_context_can_be_replaced() -> None:
    text = ContextText()
    text.context = {"theme": DarkTheme(), "user": "alice"}
    assert text.to_html() == INHERITED


def test_element_can_be_rendered_while_it_is_being_rendered() -> None:
    text = ContextText()
    outer, inner = {"user": "outer"}, {"user": "inner"}

    def nested() -> list[str]:
        return [text.context["user"], call_with_context(text, get_user, inner)]

    def get_user() -> str:
        return str(text.context["user"])

    assert call_with_context(text, nested, outer) == ["outer", "inner"]
    assert text.context == {}
