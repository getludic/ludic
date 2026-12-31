import inspect
from collections.abc import Callable, Container, Mapping
from string.templatelib import Template
from types import NoneType, UnionType
from typing import (
    Any,
    Final,
    NamedTuple,
    NotRequired,
    TypedDict,
    get_args,
    get_origin,
    get_type_hints,
)
from weakref import WeakKeyDictionary

from starlette._utils import is_async_callable
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import FormData, Headers, QueryParams
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from starlette.types import Receive, Scope, Send
from starlette.websockets import WebSocket

from ludic import checks
from ludic.annotations import Field, fits, get_form_meta, is_starting, read_field
from ludic.base import BaseElement, call_with_context, render_element
from ludic.contexts import is_javascript
from ludic.elements import Blank
from ludic.format import RenderedHTML, format_source, get_source_language, is_expanded
from ludic.link_checks import Unlinked, find_unlinked
from ludic.styles.linked import rendering_response
from ludic.types import AnyChildren, Nested, Safe
from ludic.web import datastructures as ds
from ludic.web.addresses import _walk
from ludic.web.conversions import (
    can_convert,
    convert,
    get_message,
    has_right_type,
    is_empty,
    is_option,
    read_value,
)
from ludic.web.exceptions import BadRequestError, NotFoundError
from ludic.web.function_checks import get_form_fields, reading_at_start
from ludic.web.middleware import warn_if_unlinked
from ludic.web.parsers import BaseParser, Parser, ValidationError, read_class

__all__ = (
    "LudicResponse",
    "Response",
    "HTMLResponse",
    "JSONResponse",
    "PlainTextResponse",
    "FileResponse",
    "StreamingResponse",
    "RedirectResponse",
)


def _read_content(content: Any) -> Any:
    """Change an iterator to a list, so it can be read twice, and mark finished HTML."""
    if isinstance(content, RenderedHTML):
        return Safe(content)
    is_iterator = hasattr(type(content), "__next__") and is_expanded(type(content))
    return list(content) if is_iterator else content


async def call_handler(handler: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Call the handler of a request, in a thread if it is not asynchronous.

    A generator runs there too, because it can wait for a database.
    """

    def read(response: Any) -> Any:
        if isinstance(response, tuple) and response:
            content = _read_content(response[0])
            # A named tuple stays as it is if there is nothing to read
            is_same = content is response[0]
            return response if is_same else (content, *response[1:])
        return _read_content(response)

    if is_async_callable(handler):
        return read(await handler(*args, **kwargs))
    return await run_in_threadpool(lambda: read(handler(*args, **kwargs)))


def has_element(content: Any) -> bool:
    """Check if it is an element, a t-string or finished HTML, or a list with one."""
    if isinstance(content, list | tuple):
        return any(map(has_element, content))
    if is_javascript(content):  # It is safe, but it is not HTML
        return False
    return isinstance(content, BaseElement | Template | Safe)


def _read_items(content: Any) -> Any:
    """Change generators and other collections in the content to lists, at any depth."""
    if is_expanded(type(content)) and not isinstance(content, Template):
        return [_read_items(item) for item in content]
    return content


class _Content(Blank[Any]):
    """What a handler returned, kept as it is for a response with JavaScript or CSS."""

    def __init__(self, content: Any) -> None:
        content = _read_items(content)
        super().__init__(content)
        self.content = content


def has_template(content: Any) -> bool:
    """Check if there is a t-string in what a handler returned, also in a list."""
    if isinstance(content, _Content):
        content = content.content
    if isinstance(content, list):
        return any(map(has_template, content))
    return isinstance(content, Template)


def get_element(content: Any, accepts_empty: bool = True) -> BaseElement | None:
    """Get what to render for an element, a t-string, `Safe` or a list of elements.

    Args:
        content: What a handler returned, without the status and the headers.
        accepts_empty: Whether a list without anything to render is an empty page.

    Returns:
        The element, or None if the content is something else.
    """
    if isinstance(content, BaseElement):
        return content
    is_empty = (
        accepts_empty
        and isinstance(content, list)
        and not any(item is not None for item in content)
    )
    if is_empty or (
        isinstance(content, list | Template | Safe) and has_element(content)
    ):
        return _Content(content)
    return None


def is_from_htmx(request: Request | WebSocket) -> bool:
    return request.headers.get("HX-Request") == "true"


def get_empty_response(
    request: Request | WebSocket,
    status_code: int | None = None,
    headers: Headers | None = None,
) -> Response:
    """Get the response for a handler that returned None.

    The status is 204, for which htmx leaves the page as it is. A ``DELETE`` request
    from htmx gets 200, so the empty response replaces what was deleted.
    """
    if not status_code:
        is_deleted = request.scope.get("method") == "DELETE" and is_from_htmx(request)
        status_code = 200 if is_deleted else 204
    return Response(status_code=status_code, headers=headers)


def extract_response_status_headers[T](
    raw_response: T, status_code: int | None = None, headers: Headers | None = None
) -> tuple[T, int | None, Headers | None]:
    """Extracts status code and headers from response if it is a tuple."""
    if isinstance(raw_response, tuple):
        match raw_response:
            case (_, Mapping() as headers_only):
                headers = ds.Headers(headers_only)
            case (_, int() | None as status_code):
                pass
            case (_, int() | None as status_code, Mapping() | None as all_headers):
                headers = ds.Headers(all_headers)
            case _:
                types = ", ".join(type(item).__name__ for item in raw_response)
                raise ValueError(
                    f"Invalid response tuple: ({types}). Return (element, status), "
                    "(element, headers) or (element, status, headers) in this order, "
                    "and Blank(...) for several elements."
                )
        raw_response = raw_response[0]

    return raw_response, status_code, headers


def create_response(
    content: Any,
    request: Request | WebSocket,
    status_code: int | None = None,
    headers: Headers | None = None,
) -> Response:
    """Create the response for what a handler returned, without its status and headers.

    Handlers of requests and of exceptions use it, so they can return the same things.
    """
    response: Response
    if (element := get_element(content)) is not None:
        # The handler can return the same element again, so the request must not stay in
        # its context. The element is rendered when the response is created.
        response, _ = call_with_context(
            element,
            lambda: LudicResponse(
                element, status_code=status_code or 200, headers=headers
            ),
            {"request": request},
        )
    elif isinstance(content, str | bool | int | float):
        response = PlainTextResponse(
            str(content), status_code=status_code or 200, headers=headers
        )
    elif isinstance(content, Response):
        response = content
    elif content is None:
        response = get_empty_response(request, status_code, headers)
    else:
        raise ValueError(
            f"Invalid response type: {type(content)}. Return an element, a "
            "t-string, a list of elements, a text, None or a Response, such as "
            "JSONResponse(...) for data."
        )

    return response


async def prepare_response(
    handler: Callable[..., Any],
    request: Request,
    status_code: int | None = None,
    headers: Headers | None = None,
) -> Response:
    """Prepares response for the given handler and request.

    Args:
        handler: The handler to prepare the response for.
        request: The request to prepare the response for.
        status_code: The status code to use for the response.
        headers: The headers to use for the response.

    Returns:
        The prepared response.
    """
    handler_kw = await extract_from_request(handler, request)
    try:
        raw_response = await call_handler(handler, **handler_kw)
    except TypeError as err:
        from .handler_checks import explain_missing

        explain_missing(handler, err)
        raise
    raw_response, status_code, headers = extract_response_status_headers(
        raw_response, status_code, headers
    )

    return create_response(raw_response, request, status_code, headers)


def _read_field(annotation: Any) -> Field:
    """Read the annotation, also one with a name that only type checkers know."""
    try:
        return read_field(annotation)
    except NameError:
        if is_starting.get():
            raise
        return Field(annotation, ())


def _get_types(annotation: Any) -> list[Any]:
    """Get the types of a union without ``None``, or the only one."""
    type_ = _read_field(annotation).type
    if not isinstance(type_, UnionType):
        return [type_]
    args = [arg for arg in get_args(type_) if arg is not NoneType]
    return [item for arg in args for item in _get_types(arg)]


def _can_be_text(type_: Any) -> bool:
    """Check if a text is a value of the type, or stands for one that is converted."""
    is_text = isinstance(type_, type) and issubclass(type_, str)
    return is_text or can_convert(type_) or type_ in (Any, object)


class _Parameter(NamedTuple):
    annotation: Any
    is_required: bool
    field: Field
    is_from_query: bool
    can_be_text: bool
    """A text is a value of one of the types, or can be converted to one."""

    spec: Any
    """The type for a ``Parser`` if the annotation has a function."""


_PARAMETERS: Final[WeakKeyDictionary[Any, dict[str, _Parameter]]] = WeakKeyDictionary()


def _get_item(field: Field) -> Field:
    """Get what the annotation says about one value, also for a list."""
    return _read_field(get_args(field.type)[0]) if field.collection else field


def _get_parameters(handler: Callable[..., Any]) -> dict[str, _Parameter]:
    """Read the signature of a handler once, because it takes longer than a request."""
    function = getattr(handler, "__func__", handler)  # A method is always a new object
    if (known := _PARAMETERS.get(function)) is not None:
        return known
    type_hints = get_type_hints(handler)
    full_hints = get_type_hints(handler, include_extras=True)
    create_spec: Any = TypedDict  # Type checkers know only constant names
    is_decorated = hasattr(function, "__wrapped__")
    parameters = {}
    for name, param in inspect.signature(handler).parameters.items():
        annotation = type_hints.get(name, Any)
        full_annotation = full_hints.get(name, annotation)
        field = _read_field(full_annotation)
        type_ = (item := _get_item(field)).type
        has_function = any(x.functions or get_form_meta(x) for x in (field, item))
        has_more_types = field.is_optional or isinstance(type_, UnionType)
        is_required = param.default is param.empty
        is_from_query = (
            not name.startswith("_")
            and param.kind in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY)
            and (
                any(map(_can_be_text, _get_types(type_)))
                if has_more_types
                else type_ is str or can_convert(type_)
            )
            # A decorator can give the value, for example the user who is logged in
            and not (is_decorated and is_required and not field.is_optional)
        )
        spec = None
        if is_from_query and has_function:
            value = full_annotation if is_required else NotRequired[full_annotation]
            spec = create_spec("Query", {name: value})
        types = [] if field.collection else _get_types(field.type)
        parameters[name] = _Parameter(
            annotation,
            is_required,
            field,
            is_from_query,
            any(map(_can_be_text, types)),
            spec,
        )
    _PARAMETERS[function] = parameters
    return parameters


def check_functions(handler: Callable[..., Any], path: Container[str]) -> None:
    """Report a function that can never work when the route is added.

    Args:
        handler: The handler, whose parameters are also remembered for the requests.
        path: The names in the path. There, only the value that a function returns
            counts, so the application can work with a wrong return type.
    """
    parameters: dict[str, _Parameter] = {}
    with reading_at_start(handler):
        parameters = _get_parameters(handler)
    for name, parameter in parameters.items():
        with reading_at_start(handler, name):
            if name in path:
                _ = parameter.field.parameters
            elif parameter.spec is not None:
                get_form_fields(parameter.spec)
            else:
                read_class(parameter.annotation)


def _run_functions(name: str, spec: Any, texts: list[str]) -> dict[str, Any]:
    """Read the values like a form. An exception with a status stays as in the path."""
    try:
        form = FormData([(name, text) for text in texts])
        result: dict[str, Any] = Parser(form, spec).validate()
        return result
    except ValidationError as err:
        cause = err.__cause__
        if isinstance(cause, HTTPException) and not isinstance(cause, ValidationError):
            raise cause
        message = err.errors.get(name, err.detail)
        raise BadRequestError(f"{name}: {message}") from err


def _read_query(
    name: str, field: Field, is_required: bool, spec: Any, texts: list[str]
) -> dict[str, Any]:
    """Convert the values from the query like those of a form, ``{}`` for the default.

    An empty text counts only for a ``str`` and as an option.
    """
    item = _get_item(field)
    texts = texts if field.collection or field.takes.collection else texts[-1:]
    if all(map(can_convert, types := _get_types(item.type))):
        texts = [
            text
            for text in texts
            if not is_empty(text) or any(is_option(type_, text) for type_ in types)
        ]
    if not texts:
        if not is_required:
            return {}
        if field.is_optional:
            return {name: None}
        if field.collection and not field.takes.collection:
            return {name: field.collection()}  # Nothing is chosen
        if spec is None:
            raise BadRequestError(f"{name}: {get_message(field)}")
    if spec is not None:
        return _run_functions(name, spec, texts)
    try:
        # Without ``None``, for which an empty text would stand in a form
        values = [convert(Field(item.type, ()), text) for text in texts]
    except Exception as err:
        raise BadRequestError(f"{name}: {get_message(field, texts)}") from err
    return {name: field.collection(values) if field.collection else values[0]}


def _read_path(name: str, parameter: _Parameter, value: Any) -> Any:
    """Read a value of the path. There is no page for one that does not fit.

    Other errors of a function are not about the value, for example those of a database.
    """
    field = parameter.field
    is_text = isinstance(value, str)
    type_name = getattr(field.type, "__name__", field.type)
    if not field.functions:
        if not is_text or field.type is str:
            return value  # Starlette converted it, or there is nothing to do
        if not parameter.can_be_text:
            raise TypeError(
                f"{name!r} in the path is a text and not {type_name}. Write a function "
                f"that reads it: {name}: Annotated[{type_name}, get_{name}]"
            )
        field = Field(field.type, ())  # An empty text is not ``None`` as in a form
    elif not is_text and (field.union or not fits(value, field.takes)):
        value = str(value)
    try:
        result = read_value(field, value)
    except ValidationError as err:
        raise NotFoundError(err.detail) from err
    except (ValueError, LookupError, ArithmeticError, StopIteration) as err:
        raise NotFoundError from err
    if not field.functions or has_right_type(field, result):
        return result
    if result is None or can_convert(field.type):
        raise NotFoundError
    raise TypeError(
        f"The function of {name!r} in the path returned {type(result).__name__} and "
        f"not {type_name}"
    )


_CHANGING: Final = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _can_change(request: Request) -> bool:
    """Check if the handler of the request also runs for a method such as ``POST``.

    In doubt it does: for a route without a list of methods, which accepts all, and for
    a handler that is not found.
    """
    endpoint = request.scope.get("endpoint")
    while inner := getattr(endpoint, "__dict__", {}).get("ludic_handler"):
        endpoint = inner
    if inspect.isclass(endpoint):
        # ``HEAD`` runs ``get`` if the class has no method for it
        names = ("head", "get") if request.method == "HEAD" else ("get",)
        methods: list[Any] = [
            [getattr(endpoint, name, None) for name in names],
            [getattr(endpoint, name.lower(), None) for name in _CHANGING],
        ]
        own, others = (
            {inspect.unwrap(getattr(x, "__func__", x)) for x in items if x}
            for items in methods
        )
        return bool(own & others)
    # The same function can be in two routes, or in one of them inside of a decorator
    handler: Any = inspect.unwrap(endpoint) if callable(endpoint) else None
    outer, app = request.scope.get("router"), request.scope.get("app")
    routes = [*getattr(outer, "routes", ()), *getattr(app, "routes", ())]
    places = [*_walk(routes, handler, inside=True)] if handler else []
    found = [getattr(place.route, "methods", None) for place in places]
    return not found or any(not x or _CHANGING & {*x} for x in found)


def get_sent_query(request: Request) -> FormData | None:
    """Get the values of a form with ``method="get"``, or ``None`` for one in the body.

    If the handler can also change something, a ``GET`` has an empty form. Otherwise a
    link on another website could send what only a ``POST`` could send before.
    """
    if request.method not in ("GET", "HEAD") or _can_change(request):
        return None
    return FormData([*request.query_params.multi_items()])


async def extract_from_request(  # noqa
    handler: Callable[..., Any],
    request: Request | WebSocket,
) -> dict[str, Any]:
    """Extracts parameters for given handler from the request.

    This function scans the signature of the handler and tries to extract
    the parameters from the request. It passes them to the handler as
    keyword arguments.

    A parameter of the path is converted by its type, unless Starlette did it for
    ``{id:int}``. A function can return anything: ``game: Annotated[Game, get_game]``
    gets the game for ``/games/{game}``. A value that does not fit is an error 404, also
    if the function raises a ``ValueError`` or a ``KeyError`` or returns ``None``. Other
    exceptions, such as ``ForbiddenError``, stay as they are. Decorators get the result.

    A parameter that is not in the path is read from the query and converted like a
    field of a form. A list gets all values with its name. If it is missing there or
    empty, it has its default value, only a ``str`` and an option can be empty. Without
    a default, ``X | None`` is ``None``, a list is ``[]`` and the others are an error
    400, like a text that cannot be converted. For ``int | str``, it is the first type
    that accepts the text. A function in ``Annotated`` runs as in
    :class:`Parser`, but not for the default value, and its ``NotFoundError`` or
    another ``HTTPException`` stays as it is. Behind a decorator with
    ``functools.wraps``, a parameter without a default and without ``| None`` is not
    read, because the decorator can give it.
    A name that starts with ``_`` is never read from the query. Use it for a default
    value that only your own code or a decorator changes.

    A ``Parser`` has the form, which is in the query for ``method="get"``, see
    :func:`get_sent_query`.
    """
    parameters = _get_parameters(handler)
    handler_kwargs: dict[str, Any] = {}
    # They are on only during development, see ``ludic.checks``.
    is_checked = BaseElement._init_element is not checks._init_element

    # Only those that the handler declares. ``**kwargs`` does not get the others.
    for name, value in request.path_params.items():
        if (parameter := parameters.get(name)) is None:
            continue
        if parameter.field.functions and not is_async_callable(handler):
            # In a thread like the handler, because it can wait for a database
            value = await run_in_threadpool(_read_path, name, parameter, value)
        else:
            value = _read_path(name, parameter, value)
        handler_kwargs[name] = value

    for name, parameter in parameters.items():
        if name in handler_kwargs:  # A path parameter wins
            continue
        annotation, is_required, field, is_from_query, _, spec = parameter
        if is_from_query:
            texts = request.query_params.getlist(name)
            try:
                handler_kwargs |= _read_query(name, field, is_required, spec, texts)
            except BadRequestError:
                if is_checked and not texts:
                    from .handler_checks import check_body

                    check_body(handler, request, name)
                raise
            continue
        try:
            # Defensive: issubclass only if annotation is a class
            if isinstance(request, WebSocket):
                if isinstance(annotation, type) and issubclass(annotation, WebSocket):
                    handler_kwargs[name] = request
            elif isinstance(
                origin := get_origin(annotation) or annotation, type
            ) and issubclass(origin, BaseParser):
                # The request is closed with its files after the response is sent.
                query = get_sent_query(request)
                form = await request.form() if query is None else query
                handler_kwargs[name] = annotation(form)
            elif isinstance(annotation, UnionType):
                # Nothing in the request is a value for it
                if NoneType not in get_args(annotation):
                    raise TypeError(
                        f"Request handler has an invalid signature: {annotation!r}"
                    )
                if is_required:
                    handler_kwargs.setdefault(name, None)
            elif isinstance(annotation, type) and issubclass(annotation, FormData):
                handler_kwargs[name] = await request.form()
            elif isinstance(annotation, type) and issubclass(annotation, Request):
                handler_kwargs[name] = request
            elif isinstance(annotation, type) and issubclass(annotation, QueryParams):
                handler_kwargs[name] = request.query_params
            elif isinstance(annotation, type) and issubclass(annotation, Headers):
                handler_kwargs[name] = request.headers
        except HTTPException:
            raise  # A form that cannot be read, or is too large, is not our mistake
        except Exception as exc:
            raise TypeError(
                f"Error extracting parameter '{name}' "
                f"with annotation {annotation!r}: {exc}"
            ) from exc

    if is_checked:
        from .handler_checks import check_body, check_query

        check_query(handler, handler_kwargs, request.query_params)
        if any(isinstance(value, BaseParser) for value in handler_kwargs.values()):
            check_body(handler, request)

    return handler_kwargs


class LudicResponse(HTMLResponse):
    """Response with an element, a t-string, a text or a list of them.

    A text is escaped, like among the children of an element. The result of
    ``to_html()`` is HTML. Bytes are sent as they are, because they are already encoded.

    With a content type of JavaScript, JSON or CSS, the values of a t-string are data
    in this language. With others, they are escaped for HTML, which is not safe in a
    script. Browsers would run such a response in ``<script src>`` if somebody forgot
    the type, so it has the header ``X-Content-Type-Options: nosniff``.
    """

    _unlinked: Unlinked | None = None

    def __init__(
        self,
        content: Nested[AnyChildren | None] | bytes | memoryview = None,
        status_code: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> None:
        type_ = Headers(headers).get("content-type") or media_type or self.media_type
        self._type = type_ or ""
        content = _read_items(content)
        super().__init__(content, status_code, headers, media_type, background)
        if has_template(content) and get_source_language(self._type) is None:
            self.headers.setdefault("x-content-type-options", "nosniff")

    def render(self, content: Nested[AnyChildren | None] | bytes | memoryview) -> bytes:
        if isinstance(content, bytes | memoryview):
            return bytes(content)
        if isinstance(content, RenderedHTML):
            return content.encode("utf-8")
        source = content.content if isinstance(content, _Content) else content
        if is_expanded(type(source)):
            text = format_source(source, self._type)
            if text is not None:
                return text.encode("utf-8")
        element: Any = content if hasattr(content, "to_html") else Blank(content)
        with rendering_response() as unlinked:
            html = render_element(element).encode("utf-8")
        self._unlinked = find_unlinked(unlinked)
        return html

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self._unlinked:
            warn_if_unlinked(self._unlinked, scope)
        await super().__call__(scope, receive, send)
