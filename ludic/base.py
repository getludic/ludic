import html
import sys
import threading
from abc import ABCMeta
from collections.abc import Callable, Iterator, Mapping, Sequence
from copy import copy
from typing import Any, ClassVar, Final

from .format import ElementHTML, FormatContext, format_attrs, format_element

RESPONSE_MODULES: Final = frozenset(
    {
        "bottle",  # An element returned from a handler
        "django.http.response",
        "flask.helpers",  # stream_with_context
        "quart.wrappers.response",
        "starlette.concurrency",  # StreamingResponse iterates there, also in FastAPI
        # Every item is a part of one message. Uvicorn can use the last one.
        "websockets.asyncio.connection",
        "websockets.sync.connection",
        "websockets.legacy.protocol",
        "werkzeug.wrappers.response",  # Also the responses of Flask
    }
)
"""Modules of web frameworks that iterate over the content of a response.

They get the HTML of an element as the only item, see ``BaseElement.__iter__``.
"""


class _Inherited(threading.local):
    """The contexts of the elements that this thread is just rendering, by their id."""

    def __init__(self) -> None:
        self.contexts: dict[int, dict[str, Any]] = {}


_INHERITED: Final = _Inherited()

# Functions that render an element with the context it inherits, by its ``to_html``.
RENDERERS: Final[dict[Any, Callable[[Any, Mapping[str, Any] | None], str]]] = {}


def call_with_context[T](
    element: "BaseElement",
    function: Callable[[], T],
    inherited: Mapping[str, Any] | None,
) -> tuple[T, dict[str, Any]]:
    """Call the function, during which the element has its own and the given context.

    Elements can be used again, in other pages and by other threads at the same time,
    so nothing that they inherit or set during the call stays on them.

    Returns:
        The result of the function and the context for the elements inside, with what
        the function set.
    """
    # Every component is rendered here, so this avoids merging empty dictionaries.
    if own := element._own_context:
        context = {**own, **inherited} if inherited else {**own}
    else:
        context = {**inherited} if inherited else {}
    contexts, key = _INHERITED.contexts, id(element)
    previous = contexts.get(key)
    contexts[key] = context
    try:
        result = function()
        if (current := contexts[key]) is not context:  # It was replaced
            context = {**context, **current}
        return result, context
    finally:
        if previous is None:
            del contexts[key]
        else:
            contexts[key] = previous


def render_element(
    element: "BaseElement",
    context: Mapping[str, Any] | None = None,
    attrs: Mapping[str, Any] | None = None,
) -> str:
    """Render the element with the context that it inherits, without changing it.

    Args:
        element: The element to render.
        context: The context of the parent, if the element is inside of another one.
        attrs: The attributes to use instead of the ones of the element, if given.
    """
    if context is None:
        context = _INHERITED.contexts.get(id(element), {})

    cls = type(element)
    if renderer := RENDERERS.get(cls.to_html):
        return renderer(element, context)
    if (
        cls.to_html is BaseElement.to_html
        and cls._format_children is BaseElement._format_children
        and cls._format_attributes is BaseElement._format_attributes
    ):
        if own := element._own_context:
            context = {**own, **context}
        return element._to_html_with(attrs, context)

    # It can use its attributes and its context in any way
    if attrs is not None:
        element = copy(element)
        element.attrs = attrs
    return call_with_context(element, element.to_html, context)[0]


class BaseElement(metaclass=ABCMeta):
    html_header: ClassVar[str | None] = None
    html_name: ClassVar[str | None] = None
    void_element: ClassVar[bool] = False

    formatter: ClassVar[FormatContext] = FormatContext("element_formatter")
    formatter_fstring_wrap_in: ClassVar[type["BaseElement"] | None] = None

    children: Sequence[Any]
    attrs: Mapping[str, Any]

    def __init__(self, *children: Any, **attrs: Any) -> None:
        self._own_context: dict[str, Any] = {}
        self.children = self.formatter.extract(
            *children, WrapIn=self.formatter_fstring_wrap_in
        )
        self.attrs = attrs

    @property
    def context(self) -> dict[str, Any]:
        """Data passed down to all nested elements when they are rendered.

        While the element is rendered, this includes the data that it inherits. Neither
        they nor what ``render`` sets stay there, because the element can be used again
        somewhere else.
        """
        if (inherited := _INHERITED.contexts.get(id(self))) is not None:
            return inherited
        return self._own_context

    @context.setter
    def context(self, value: dict[str, Any]) -> None:
        if id(self) in _INHERITED.contexts:
            _INHERITED.contexts[id(self)] = value
        else:
            self._own_context = value

    def __str__(self) -> str:
        """Render the element to a string that templates do not escape.

        ``{{ element }}`` in a Django template needs this, see :class:`ElementHTML`.
        As a child or an attribute in Ludic, the string is escaped like any other.
        """
        return ElementHTML(render_element(self))

    def __bytes__(self) -> bytes:
        return render_element(self).encode("utf-8")

    def __format__(self, _: str) -> str:
        return self.formatter.append(self)

    def __html__(self) -> str:
        """Render the element for libraries supporting the ``__html__`` protocol.

        Jinja2, MarkupSafe and Django functions such as ``format_html`` write the result
        as it is instead of escaping it. Django templates call ``str()`` first, so they
        find this method on the string returned by ``__str__``.

        That is meant for the content of a page. The quotes in the HTML are not escaped,
        so do not write an element inside of an attribute in a template.
        """
        return render_element(self)

    def _repr_html_(self) -> str:
        """Render the element as the rich output of a notebook cell."""
        return render_element(self)

    def __len__(self) -> int:
        return len(self.children)

    def __iter__(self) -> Iterator[Any]:
        """Iterate over the children, or over the whole HTML in a response class.

        ``HttpResponse(element)`` and similar classes iterate over their content and
        send the items. Nothing but the caller tells them from ``*element``.
        """
        try:
            is_response = sys._getframemodulename(1) in RESPONSE_MODULES  # type: ignore[attr-defined,unused-ignore]
        except Exception:  # Not every Python has the function
            is_response = False
        return iter((render_element(self),) if is_response else self.children)

    def __repr__(self) -> str:
        return self.to_string(pretty=False)

    def __eq__(self, other: Any) -> bool:
        return (
            type(self) is type(other)
            and self.children == other.children
            and self.attrs == other.attrs
        )

    def _format_attributes(
        self, is_html: bool = False, attrs: Mapping[str, Any] | None = None
    ) -> str:
        attrs = format_attrs(
            self.attrs if attrs is None else attrs,
            is_html=is_html,
            html_name=self.html_name,
        )
        # Values are always double-quoted, so a double quote is the only character
        # that could end the value early. Escaping it here covers every value type,
        # including the ones marked as safe.
        if not is_html:  # For to_string()
            attrs = {key: html.escape(value, False) for key, value in attrs.items()}
        return " ".join(
            f'{key}="{value.replace('"', "&quot;")}"' for key, value in attrs.items()
        )

    def _format_children(self, context: Mapping[str, Any] | None = None) -> str:
        formatted = ""
        if context is None:
            context = self.context
        for child in self.children:
            if isinstance(child, BaseElement):
                formatted += render_element(child, context)
            else:
                formatted += format_element(child)
        return formatted

    @property
    def aliased_attrs(self) -> dict[str, Any]:
        """Attributes as a dict with keys renamed to their aliases."""
        return format_attrs(self.attrs, html_name=self.html_name)

    @property
    def text(self) -> str:
        """Get the text content of the element."""
        return "".join(
            child.text if isinstance(child, BaseElement) else str(child)
            for child in self.children
        )

    def is_simple(self) -> bool:
        """Check if the element is simple (i.e. contains only one primitive type)."""
        return len(self) == 1 and isinstance(self.children[0], str | int | float | bool)

    def has_attributes(self) -> bool:
        """Check if the element has any attributes."""
        return bool(self.attrs)

    def to_string(self, pretty: bool = True, _level: int = 0) -> str:
        """Convert the element tree to a string representation.

        This is for people and shows the names of components. Use ``to_html()`` for
        a page. Texts are escaped here too, in case that somebody mistakes the two.

        Args:
            pretty (bool, optional): Whether to indent the string. Defaults to True.

        Returns:
            str: The string representation of the element tree.
        """
        indent = "  " * _level if pretty else ""
        name = self.__class__.__name__
        element = f"<{name}"

        if self.has_attributes():
            element += f" {self._format_attributes()}"

        if self.children:
            prefix, sep, suffix = "", "", ""
            if pretty and (not self.is_simple() or self.has_attributes()):
                prefix, sep, suffix = f"\n{indent}  ", f"\n{indent}  ", f"\n{indent}"

            children_str = sep.join(
                child.to_string(pretty=pretty, _level=_level + 1)
                if isinstance(child, BaseElement)
                else format_element(child)
                for child in self.children
            )

            element += f">{prefix}{children_str}{suffix}</{name}>"
        else:
            element += " />"

        return element

    def to_html(self) -> str:
        """Convert an element tree to an HTML string."""
        return self._to_html_with()

    def _to_html_with(
        self,
        attrs: Mapping[str, Any] | None = None,
        context: Mapping[str, Any] | None = None,
    ) -> str:
        """Render the element, with other attributes and context than its own if given.

        An element with its own ``_format_children`` finds the context in ``context``.
        """
        element_tag = f"{self.html_header}\n" if self.html_header else ""
        if not self.children:
            children_str = ""
        elif context is None:
            children_str = self._format_children()
        else:
            children_str = self._format_children(context)

        element_tag += f"<{self.html_name}"
        if attrs:
            attributes_str = self._format_attributes(is_html=True, attrs=attrs)
            element_tag += f" {attributes_str}"
        elif self.has_attributes():
            attributes_str = self._format_attributes(is_html=True)
            element_tag += f" {attributes_str}"

        if not self.void_element:
            element_tag += f">{children_str}</{self.html_name}>"
        else:
            element_tag += ">"

        return element_tag
