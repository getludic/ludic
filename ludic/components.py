from abc import ABCMeta, abstractmethod
from collections.abc import MutableMapping, Sequence
from copy import copy
from functools import lru_cache
from typing import Any, ClassVar, Final, Unpack, override

from .attrs import AttrText, GlobalAttrs, _GlobalAttrs
from .base import (
    _INHERITED,
    WRITERS,
    BaseElement,
    Context,
    _write_base_element,
    call_with_context,
    write_element,
)
from .elements import Blank as Blank
from .elements import Element, ElementStrict
from .format import RenderedHTML, format_html_attrs
from .html import div, span
from .styles import Theme
from .styles.themes import get_context_theme
from .styles.types import GlobalStyles
from .types import AnyChildren, Nested, TAttrs, TChildren, TChildrenArgs
from .utils import get_element_attrs_annotations

COMPONENT_REGISTRY: MutableMapping[str, list[type[BaseComponent]]] = {}
_CATALOG: Final[list[type[BaseComponent]]] = []
"""Those of the catalog, which are few also in a large application."""

_RENDER_PATH_NOTE: Final = "While rendering: "


def _add_render_path(exc: Exception, path: Sequence[str]) -> None:
    """Note on the exception which components were being rendered.

    The exception passes through every component on its way up. The note written
    by a nested component is replaced with one that starts at the outer component,
    so the exception ends up with a single note such as:

        While rendering: Page > PeopleTable > Table > TableRow
    """
    notes: list[str] = getattr(exc, "__notes__", [])
    for index, note in enumerate(notes):
        if note.startswith(_RENDER_PATH_NOTE):
            path = [*path, note.removeprefix(_RENDER_PATH_NOTE)]
            del notes[index]
            break
    exc.add_note(_RENDER_PATH_NOTE + " > ".join(path))


class BaseComponent(BaseElement, metaclass=ABCMeta):
    classes: ClassVar[Sequence[str]] = []
    styles: ClassVar[GlobalStyles] = {}
    _is_component = True

    @property
    def theme(self) -> Theme:
        """Get the theme of the element.

        It is the one of ``theme.use(...)`` for the element or for what it is in, then
        the one of the :class:`ludic.catalog.pages.Head` in the page, and then the
        default theme.
        """
        return get_context_theme(self.context)

    def __init_subclass__(cls) -> None:
        COMPONENT_REGISTRY.setdefault(cls.__name__, [])
        COMPONENT_REGISTRY[cls.__name__].append(cls)
        if cls.__module__.startswith("ludic.catalog."):
            _CATALOG.append(cls)

    def attrs_for(self, cls: type[BaseElement]) -> dict[str, Any]:
        """Get the attributes of this component that are defined in the given element.

        This is useful so that you can pass common attributes to an element
        without having to pass them from a parent one by one. Attributes such as
        ``data_id`` are passed like ``dataset`` and ``hx_on_click`` like ``hx_on``.

        Args:
            cls (type[BaseElement]): The element to get the attributes of.

        """
        known = get_element_attrs_annotations(cls)
        return {
            key: value
            for key, value in self.attrs.items()
            if key in known
            or ("dataset" in known and key.startswith(("data_", "data-")))
            or ("hx_on" in known and key.startswith(("hx_on_", "hx-on")))
        }

    def to_html(self) -> str:
        out: list[str] = []
        _write_component(self, out, _INHERITED.contexts.get(id(self)))
        return RenderedHTML("".join(out))

    @abstractmethod
    def render(self) -> BaseElement:
        """Render the component as an instance of :class:`BaseElement`."""


def _get_list(classes: str | Sequence[str] | None) -> Sequence[str]:
    """Get the classes, which can also be written as one string."""
    if classes is None:
        return ()
    return (classes,) if isinstance(classes, str) else classes


def _get_render_error(component: str, result: Any) -> Exception | None:
    """Get an error if the result of ``render`` is not an element."""
    if isinstance(result, type):
        text = f"the class {result.__name__}, but it has to return an element. "
        text += f"Write {result.__name__}(...)."
    elif not hasattr(result, "to_html"):
        # Elements in a list would be rendered by its repr, which can fail as well.
        shown = result is None or isinstance(result, str)
        name = repr(result) if shown else f"a {type(result).__name__}"
        text = f"{name:.80}, but it has to return an element. "
        text += "Return Blank(...) for a text, several elements or nothing."
    else:
        return None
    return TypeError(f"{component}.render() returned {text}")


_MAX_CACHED_CLASSES: Final = 500
"""The length of classes to keep, enough for a long list of utilities of Tailwind.

Classes can contain values of users, so a long text must not stay in the memory.
"""


def _are_plain(classes: list[Any]) -> bool:
    """Check if all classes are texts, so that they can be joined to one.

    An empty text would leave a space there. ``Safe`` is not escaped, so it must not
    get to the cache, where ``Safe("a")`` and ``"a"`` are the same.
    """
    for name in classes:  # Faster than all(...)
        if type(name) is not str or not name:
            return False
    return True


@lru_cache(maxsize=1024)
def _format_classes(classes: str) -> str:
    """Format classes, of which a page has only a few combinations again and again."""
    return format_html_attrs({"class_": classes}, None)


def _write_with_classes(
    element: BaseElement, classes: list[str], out: list[str], context: Context
) -> None:
    """Write the element with the classes of the components that rendered it.

    The element and its list of classes can be used again, by the same component or
    elsewhere, so neither of them is changed.
    """
    cls = type(element)
    is_usual = (
        cls.to_html is BaseElement.to_html
        and cls._format_attributes is BaseElement._format_attributes
    )
    if is_usual and not element.attrs and _are_plain(classes):
        text = " ".join(classes)
        if len(text) <= _MAX_CACHED_CLASSES:
            formatted = _format_classes(text)
            _write_base_element(element, out, context, None, formatted)
            return

    attrs = {**element.attrs}
    if "classes" in attrs:
        classes = [*_get_list(attrs["classes"]), *classes]
    attrs["classes"] = classes

    if is_usual:
        _write_base_element(element, out, context, attrs)
    else:  # It can use its attributes in any way
        element = copy(element)
        element.attrs = attrs
        write_element(element, out, context)


def _write_component(
    component: BaseComponent, out: list[str], context: Context
) -> None:
    dom: Any = component
    classes: list[str] = []
    path: list[str] = []

    try:
        # The same as isinstance, which is slow for abstract classes.
        while getattr(dom, "_is_component", False):
            path.append(type(dom).__name__)
            own = dom.classes
            classes += own if type(own) is list else _get_list(own)
            dom, context = call_with_context(dom, dom.render, context)

        if classes:
            _write_with_classes(dom, classes, out, context)
        else:
            write_element(dom, out, context)
    except Exception as exc:
        # Checking every result before would make all components slower.
        if isinstance(dom, type) and getattr(dom, "_is_component", False):
            path.pop()
        if error := _get_render_error(path[-1], dom):
            _add_render_path(error, path)
            raise error from None
        _add_render_path(exc, path)
        raise


WRITERS[BaseComponent.to_html] = _write_component


class Component(Element[TChildren, TAttrs], BaseComponent):
    """Base class for components.

    A component subclasses an :class:`Element` and represents any element
    that can be rendered in Ludic.

    Example usage:

        class PersonAttrs(Attributes):
            age: NotRequired[int]

        class Person(Component[PersonAttrs]):
            @override
            def render(self) -> dl:
                return dl(
                    dt("Name"),
                    dd(self.attrs["name"]),
                    dt("Age"),
                    dd(self.attrs.get("age", "N/A")),
                )

    Now the component can be used in any other component or element:

        >>> div(Person(name="John Doe", age=30), id="person-detail")

    """


class ComponentStrict(ElementStrict[*TChildrenArgs, TAttrs], BaseComponent):
    """Base class for strict components.

    A component subclasses an :class:`ElementStrict` and represents any
    element that can be rendered in Ludic. The difference between
    :class:`Component` and :class:`ComponentStrict` is that the latter
    expects concrete types of children. It allows specification
    of each child's type.

    Example usage:

        class PersonAttrs(Attributes):
            age: NotRequired[int]

        class Person(ComponentStrict[str, str, PersonAttrs]):
            @override
            def render(self) -> dl:
                return dl(
                    dt("Name"),
                    dd(" ".join(self.children),
                    dt("Age"),
                    dd(self.attrs.get("age", "N/A")),
                )

    Valid usage would look like this:

        >>> div(Person("John", "Doe", age=30), id="person-detail")

    In this case, we specified that Person expects two string children.
    First child is the first name, and the second is the second name.
    We also specify age as an optional key-word argument.
    """

    # The position and the type of each child are declared, so a list is one child.
    _keeps_lists = True


class Block(Component[AnyChildren, GlobalAttrs]):
    """Component rendering as a div."""

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        return div(*self.children, **self.attrs)


class Inline(Component[AnyChildren, GlobalAttrs]):
    """Component rendering as a span."""

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> span:
        return span(*self.children, **self.attrs)
