import re
from typing import Any, Final

from django.http import HttpResponse

from ludic.elements import Blank
from ludic.format import RenderedHTML, expand, format_source, is_expanded
from ludic.types import AnyChildren

# Browsers read a response with an unknown type or without one as HTML.
_HTML_TYPE_RE: Final = re.compile(
    r"html|^[^/]*$|^(\*/\*|(unknown|application)/unknown)$"
)
_PLAIN_TYPES: Final = frozenset(
    {
        *("text/plain", "text/csv", "text/tab-separated-values", "text/calendar"),
        *("text/markdown", "text/x-markdown", "text/yaml", "application/yaml"),
    }
)


class LudicResponse(HttpResponse):
    """Class representing Ludic response for Django View.

    Usage:

        from django.http import HttpRequest

        from ludic.html import p
        from ludic.contrib.django import LudicResponse

        def index(request: HttpRequest) -> LudicResponse:
            return LudicResponse(p("Hello, World!"))

    A text is escaped like in an element. An element, the result of its ``to_html()``,
    ``Safe`` and ``mark_safe`` of Django are HTML. With another content type, such as
    ``text/plain``, a text stays as it is.

    The values in a t-string are written for the content type: as data in JavaScript,
    JSON and CSS, and as they are in plain texts such as CSV, Markdown and YAML. In all
    other types, such as HTML and SVG, the whole t-string is a text, as among children.
    So your own tags are escaped too. Pass elements.
    """

    def __init__(self, content: AnyChildren = "", *args: Any, **kwargs: Any) -> None:
        super().__init__(b"", *args, **kwargs)
        type_ = self.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        self.content = _format(content, type_)


def _format(content: Any, type_: str) -> Any:
    """Format the content of a response with the content type."""
    if isinstance(content, RenderedHTML | bytes | memoryview):
        return content
    if hasattr(content, "__html__"):
        return content.__html__()
    if not is_expanded(type(content)):  # Not a t-string or a list
        is_text = content is not None and not _HTML_TYPE_RE.search(type_)
        return str(content) if is_text else Blank(content).to_html()
    if type_ in _PLAIN_TYPES:
        return "".join([str(item) for item in expand([content]) if item is not None])
    source = format_source(content, type_)
    return Blank(content).to_html() if source is None else source
