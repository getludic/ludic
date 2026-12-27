from abc import ABCMeta
from collections.abc import Iterator, Mapping, Sequence
from typing import Any, ClassVar

from .format import ElementHTML, FormatContext, format_attrs, format_element


class BaseElement(metaclass=ABCMeta):
    html_header: ClassVar[str | None] = None
    html_name: ClassVar[str | None] = None
    void_element: ClassVar[bool] = False

    formatter: ClassVar[FormatContext] = FormatContext("element_formatter")
    formatter_fstring_wrap_in: ClassVar[type["BaseElement"] | None] = None

    children: Sequence[Any]
    attrs: Mapping[str, Any]
    context: dict[str, Any]

    def __init__(self, *children: Any, **attrs: Any) -> None:
        self.context = {}
        self.children = self.formatter.extract(
            *children, WrapIn=self.formatter_fstring_wrap_in
        )
        self.attrs = attrs

    def __str__(self) -> str:
        """Render the element to a string that templates do not escape.

        ``{{ element }}`` in a Django template needs this, see :class:`ElementHTML`.
        As a child or an attribute in Ludic, the string is escaped like any other.
        """
        return ElementHTML(self.to_html())

    def __bytes__(self) -> bytes:
        return self.to_html().encode("utf-8")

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
        return self.to_html()

    def _repr_html_(self) -> str:
        """Render the element as the rich output of a notebook cell."""
        return self.to_html()

    def __len__(self) -> int:
        return len(self.children)

    def __iter__(self) -> Iterator[Any]:
        return iter(self.children)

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
        return " ".join(
            f'{key}="{value.replace('"', "&quot;")}"' for key, value in attrs.items()
        )

    def _format_children(self) -> str:
        formatted = ""
        for child in self.children:
            if self.context and isinstance(child, BaseElement):
                child.context.update(self.context)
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
                else str(child)
                for child in self.children
            )

            element += f">{prefix}{children_str}{suffix}</{name}>"
        else:
            element += " />"

        return element

    def to_html(self) -> str:
        """Convert an element tree to an HTML string."""
        return self._to_html_with()

    def _to_html_with(self, attrs: Mapping[str, Any] | None = None) -> str:
        """Render the element, with other attributes than its own if given."""
        element_tag = f"{self.html_header}\n" if self.html_header else ""
        children_str = self._format_children() if self.children else ""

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
