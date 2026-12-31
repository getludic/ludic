import sys
import threading
import warnings
from abc import ABCMeta
from collections.abc import Callable, Iterator, Mapping, Sequence
from types import FrameType
from typing import Any, ClassVar, Final

from .format import (
    PLAIN,
    ElementHTML,
    RenderedHTML,
    Template,
    escape,
    expand,
    format_attrs,
    format_element,
    format_html_attrs,
    process_template,
)
from .utils import never_has_children

type Context = Mapping[str, Any] | None
type Writer = Callable[[Any, list[str], Context], None]

WRITERS: Final[dict[Any, Writer]] = {}
"""Functions that write an element to a list of strings, by its method ``to_html``.

Joining one list at the end is faster than joining the HTML of every element again in
each of its parents. The key is the method and not the class, so an element with its own
``to_html`` has no writer and the method is called.
"""

RESPONSE_MODULES: Final = frozenset(
    {
        "bottle",  # An element returned from a handler
        "django.http.response",
        "flask.helpers",  # stream_with_context
        "quart.wrappers.response",
        "starlette.concurrency",  # StreamingResponse iterates there, also in FastAPI
        "werkzeug.wrappers.response",  # Also the responses of Flask
    }
)
"""Modules of web frameworks that iterate over the content of a response.

They get the HTML of an element as the only item, see ``BaseElement.__iter__``.
"""


_FASTAPI_HINT: Final = (
    "Call add_ludic(app) from ludic.contrib.fastapi before the routes of the "
    "application, and create a router with APIRouter(route_class=LudicRoute)."
)


def _is_used_by_fastapi() -> bool:
    """Check if FastAPI asks Pydantic about the type, and not a model or somebody else.

    Those can catch the error of Pydantic, as ``pydantic.InstanceOf`` does.
    """
    frame: FrameType | None = sys._getframe(2)
    while frame:
        name: str = frame.f_globals.get("__name__", "")
        if name == "pydantic.functional_validators":
            return False
        if not name.startswith("pydantic."):
            return name.startswith("fastapi.")
        frame = frame.f_back
    return False


def _warn_about_json(element: BaseElement) -> None:
    from .checks import LudicWarning  # It imports this module

    name = type(element).__name__
    warnings.warn(
        f"FastAPI sends {name} as JSON and not as HTML. {_FASTAPI_HINT} "
        f"Inside of other data, write {name}(...).to_html().",
        LudicWarning,
        stacklevel=3,
    )


class _Inherited(threading.local):
    """The contexts of the elements that this thread is just rendering, by their id."""

    def __init__(self) -> None:
        self.contexts: dict[int, dict[str, Any]] = {}


_INHERITED: Final = _Inherited()


def _merge(own: dict[str, Any], inherited: Mapping[str, Any]) -> dict[str, Any]:
    """Merge the contexts. What is inherited wins, except for the theme.

    So ``theme.use(part)`` also works inside of a page with another theme.
    """
    context = {**own, **inherited}
    if "theme" in own:
        context["theme"] = own["theme"]
    return context


def call_with_context[T](
    element: BaseElement, function: Callable[[], T], inherited: Context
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
        context = _merge(own, inherited) if inherited else {**own}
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


def _get_context(element: BaseElement, context: Context) -> Context:
    """Get the context of the element together with the one that it inherits."""
    if own := element._own_context:
        return _merge(own, context) if context else own
    return context


def write_element(element: BaseElement, out: list[str], context: Context) -> None:
    """Write the HTML of an element, which inherits the context, to the list."""
    if writer := WRITERS.get(type(element).to_html):
        writer(element, out, context)
    elif isinstance(element, BaseElement):
        out.append(call_with_context(element, element.to_html, context)[0])
    else:
        out.append(element.to_html())


def render_element(element: BaseElement) -> str:
    """Get the HTML of an element that is not inside of another one."""
    out: list[str] = []
    write_element(element, out, _INHERITED.contexts.get(id(element)))
    return "".join(out)


def write_children(element: BaseElement, out: list[str], context: Context) -> None:
    """Write the HTML of the children of an element to the list.

    Args:
        element: The element to write the children of.
        out: The list to write to.
        context: The context of the parent, which the element inherits.
    """
    context = _get_context(element, context)

    for child in element.children:
        cls = type(child)
        if cls is str:  # The most common type, so it goes first
            out.append(escape(child))
        elif writer := WRITERS.get(getattr(cls, "to_html", None)):
            writer(child, out, context)
        elif child is None:  # It stays in the children, so it keeps their positions
            continue
        elif cls is int:
            out.append(str(child))
        elif isinstance(child, BaseElement):
            write_element(child, out, context)
        else:
            out.append(format_element(child))


def _write_base_element(
    element: BaseElement,
    out: list[str],
    context: Context,
    attrs: Mapping[str, Any] | None = None,
    formatted_attrs: str | None = None,
) -> None:
    """Write the HTML of an element, with other attributes than its own if given.

    They can also be given as the text that is written in the tag.
    """
    if element.html_header:
        out.append(f"{element.html_header}\n")

    name = element.html_name
    children = element.children
    text: str | None = None
    if not children:
        text = ""
    elif len(children) == 1 and type(children[0]) is str:
        # Nothing in the element can use the context, so it is not inherited.
        text = escape(children[0])

    # The children go before the attributes, because rendering them can change those:
    # the ``render`` of a component can change a list which it shares with this element.
    # The start tag is filled in later.
    start = len(out)
    if text is None:
        out.append("")
        write_children(element, out, context)

    if formatted_attrs is None:
        if attrs:
            formatted_attrs = format_html_attrs(attrs, name)
        elif element.attrs:
            formatted_attrs = element._format_attributes(is_html=True)
    tag = f"<{name} {formatted_attrs}>" if formatted_attrs else f"<{name}>"

    if element.void_element:
        out[start:] = [tag]
    elif text is None:
        out[start] = tag
        out.append(f"</{name}>")
    else:
        out.append(f"{tag}{text}</{name}>")


class BaseElement(metaclass=ABCMeta):
    html_header: ClassVar[str | None] = None
    html_name: ClassVar[str | None] = None
    void_element: ClassVar[bool] = False
    _is_component: ClassVar[bool] = False
    _keeps_lists: ClassVar[bool] = False

    # Support for wrapping processed template strings in a specific element
    template_wrap_in: ClassVar[type[BaseElement] | None] = None

    children: Sequence[Any]
    attrs: Mapping[str, Any]

    # Most elements never need the context, so it is created when it is first used.
    _own_context: dict[str, Any] | None = None

    def __init__(self, *children: Any, **attrs: Any) -> None:
        self._init_element(children, attrs)

    def _init_element(
        self, children: tuple[Any, ...], attrs: Mapping[str, Any]
    ) -> None:
        """Initialize the element without unpacking the arguments again.

        Every ``__init__`` that only passes ``*children`` and ``**attrs`` to the next
        one copies them. The elements in Ludic call this method instead, because it
        takes less than half of the time.
        """
        self.attrs = attrs
        for child in children:
            if type(child) not in PLAIN:
                self.children = self._expand_children(children)
                break
        else:
            self.children = children

    def _expand_children(self, children: tuple[Any, ...]) -> tuple[Any, ...]:
        """Replace t-strings and lists in the children with their parts and items."""
        wrap_in = self.template_wrap_in
        if len(children) == 1 and type(children[0]) is Template:  # The most common
            return process_template(children[0], wrap_in, True)
        return tuple(expand(children, wrap_in, self._keeps_lists))

    @property
    def context(self) -> dict[str, Any]:
        """Data passed down to all nested elements when they are rendered.

        While the element is rendered, this includes the data that it inherits. Neither
        they nor what ``render`` sets stay there, because the element can be used again
        somewhere else.
        """
        if (inherited := _INHERITED.contexts.get(id(self))) is not None:
            return inherited
        context = self._own_context
        if context is None:
            # Threads can share an element, so this has to be atomic.
            context = self.__dict__.setdefault("_own_context", {})
        return context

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
            module = sys._getframemodulename(1)
        except Exception:  # Not every Python has the function
            module = None
        if module == "fastapi.encoders":  # The route is not a `LudicRoute`
            _warn_about_json(self)
        is_response = module in RESPONSE_MODULES
        return iter((render_element(self),) if is_response else self.children)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: Any, handler: Callable[[Any], Any]
    ) -> Any:
        """Say what to do if FastAPI takes an element for data.

        A model of Pydantic can have an element with ``arbitrary_types_allowed``.
        """
        try:
            return handler(source)
        except Exception as error:
            if not _is_used_by_fastapi():
                raise
            raise TypeError(
                f"{cls.__name__} is an element of Ludic, so FastAPI cannot use it as "
                f"data. If a handler returns it: {_FASTAPI_HINT}"
            ) from error

    def __repr__(self) -> str:
        return self.to_string(pretty=False)

    def __eq__(self, other: Any) -> bool:
        return (
            type(self) is type(other)
            and self.children == other.children
            and (
                self.attrs == other.attrs
                # Two t-strings are never equal, so their texts are compared.
                or Template
                in {*map(type, (*self.attrs.values(), *other.attrs.values()))}
                and self.aliased_attrs == other.aliased_attrs
            )
        )

    def _format_attributes(self, is_html: bool = False) -> str:
        if is_html:
            return format_html_attrs(self.attrs, self.html_name)
        attrs = format_attrs(self.attrs, html_name=self.html_name)
        return " ".join(
            [
                f'{key}="{escape(value).replace('"', "&quot;")}"'
                for key, value in attrs.items()
            ]
        )

    def _format_children(self) -> str:
        out: list[str] = []
        write_children(self, out, _INHERITED.contexts.get(id(self)))
        return "".join(out)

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
            if child is not None
        )

    def is_simple(self) -> bool:
        """Check if the element is simple (i.e. contains only one primitive type)."""
        return len(self) == 1 and isinstance(self.children[0], str | int | float | bool)

    def __bool__(self) -> bool:
        """Check if the element has children, or if it can never have any.

        ``ul(*rows) or p("Nothing here")`` finds out if there are rows. An element such
        as ``img`` is never empty, so ``icon and span(icon)`` shows the icon.
        """
        return never_has_children(type(self)) or bool(self.children)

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

        children = [child for child in self.children if child is not None]
        if children:
            prefix, sep, suffix = "", "", ""
            if pretty and (not self.is_simple() or self.has_attributes()):
                prefix, sep, suffix = f"\n{indent}  ", f"\n{indent}  ", f"\n{indent}"

            children_str = sep.join(
                child.to_string(pretty=pretty, _level=_level + 1)
                if isinstance(child, BaseElement)
                else format_element(child)
                for child in children
            )

            element += f">{prefix}{children_str}{suffix}</{name}>"
        else:
            element += " />"

        return element

    def to_html(self) -> str:
        """Convert an element tree to an HTML string.

        It is a string anywhere, so templates escape it. Pass the element itself to
        them. Only the responses know it, see :class:`RenderedHTML`.
        """
        out: list[str] = []
        _write_base_element(self, out, _INHERITED.contexts.get(id(self)))
        return RenderedHTML("".join(out))


WRITERS[BaseElement.to_html] = _write_base_element
