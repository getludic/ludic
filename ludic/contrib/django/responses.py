import re
from typing import Any, Final

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.utils.module_loading import import_string

from ludic.elements import Blank
from ludic.format import RenderedHTML, expand, format_source, is_expanded
from ludic.link_checks import Unlinked, find_unlinked, is_checked, warn_about_styles
from ludic.styles.linked import rendering_response
from ludic.types import AnyChildren

from .middlewares import LinkedStyles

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


_REPAIR: Final = (
    "Add 'ludic.contrib.django.LinkedStyles' to MIDDLEWARE in the settings, before a "
    "middleware that checks the login and after GZipMiddleware."
)
_warned: Final[list[bool]] = []  # A process has only one application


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

    _unlinked: Unlinked | None = None

    def __init__(self, content: AnyChildren = "", *args: Any, **kwargs: Any) -> None:
        super().__init__(b"", *args, **kwargs)
        type_ = self.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        with rendering_response() as unlinked:
            self.content = _format(content, type_)
        if unlinked and not _warned and is_checked(settings.DEBUG):
            self._unlinked = find_unlinked(unlinked)

    def close(self) -> None:
        """Close the response after it was sent, which only a server or a client does.

        Django lets it close the request too, so the request is known here.
        """
        closers = getattr(self, "_resource_closers", ())  # It is private in Django
        owners = [getattr(closer, "__self__", None) for closer in closers]
        super().close()
        if self._unlinked and not _warned:
            requests = [x for x in owners if isinstance(x, HttpRequest)]
            if requests and _is_unlinked(requests[0]):
                _warned.append(True)
                warn_about_styles(self._unlinked, _REPAIR)


def _is_unlinked(request: HttpRequest) -> bool:
    """Check if it is not a part of a page for htmx, and the middleware is missing.

    It does not run for the response of another one before it.
    """
    if "HX-Request" in request.headers:
        return False
    classes = map(import_string, settings.MIDDLEWARE)
    return not any(isinstance(x, type) and issubclass(x, LinkedStyles) for x in classes)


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
