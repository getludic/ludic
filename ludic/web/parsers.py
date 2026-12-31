from abc import ABCMeta, abstractmethod
from collections.abc import Callable, Iterable, Mapping
from functools import partial
from types import get_original_bases
from typing import (
    Any,
    Generic,
    Protocol,
    TypeVar,
    cast,
    get_args,
    get_origin,
    override,
)

from starlette.datastructures import FormData, UploadFile

from ludic.annotations import Field, get_form_meta
from ludic.checks import FormEncodingWarning, warn_caller
from ludic.types import TAttrs

from .conversions import (
    NotChosenError,
    can_convert,
    convert,
    get_message,
    get_missing,
    has_more_than_text,
    has_right_type,
    is_empty,
    is_file,
    is_not_chosen,
    is_nothing,
    read_values,
    run,
)
from .exceptions import BadRequestError
from .function_checks import get_form_fields, warn_about_result

Parsers = dict[str, Callable[[Any], Any]]


class ValidationError(BadRequestError):
    """The data from a form are not valid.

    A function of a field raises it with one message, which is for developers and for
    the person who fills in the form: ``ValidationError("Enter an email address.")``.

    A check of the whole form names the fields, and :func:`create_fields` from
    ``ludic.catalog.forms`` shows the messages:

        raise ValidationError(errors={"email": "This email is already used."})

    These are all messages that :class:`Parser` writes by itself. They change only with
    a note in the release, so they can be the keys of a translation:

    - "Choose a file."
    - "Choose one of the options."
    - "Enter a date and a time."
    - "Enter a date."
    - "Enter a number."
    - "Enter a time."
    - "Enter a valid value."
    - "Enter a whole number."
    - "Fill in this field."

    With gettext: ``{name: _(text) for name, text in error.errors.items()}``.

    Args:
        detail (str): The text of the response if nothing catches the error. By default,
            it is all messages in ``errors``, each in its own line with its name.
        errors (Mapping[str, str]): Messages for the person, by the names of the fields.
    """

    errors: Mapping[str, str]

    def __init__(
        self, detail: str | None = None, *, errors: Mapping[str, str] | None = None
    ) -> None:
        self.errors = dict(errors or {})
        self._has_own_text = detail is not None
        if detail is None:
            lines = [f"{name}: {text}" for name, text in self.errors.items()]
            detail = "\n".join(lines) or "Bad Request"
        super().__init__(detail=detail)


def _create_error(note: str, errors: Mapping[str, str]) -> ValidationError:
    """Create an error whose text for developers is only in the traceback."""
    error = ValidationError(errors=errors)
    error.add_note(note)
    return error


def not_empty(value: str) -> str:
    """Do not accept an empty text, or one with only spaces.

    Example:

        class Book(Attrs):
            title: Annotated[str, not_empty]

    The message is "Fill in this field.", or ``error_message`` of its ``FieldMeta``.
    The text stays as it was written, also with spaces around it. A field that
    ``Fields(..., spec=Book)`` or ``create_fields`` make is ``required``, so the browser
    says it too.
    """
    if not value.strip():
        raise ValueError("The text is empty")
    return value


not_empty.__dict__["_is_not_empty"] = True  # See ``Field.must_be_filled``


class SubmittedForm(Protocol):
    """The form of any framework, for example ``request.POST`` of Django."""

    def items(self) -> Iterable[tuple[str, Any]]: ...

    def getlist(self, key: str, /) -> list[Any]: ...


class BaseParser(Generic[TAttrs], metaclass=ABCMeta):
    _form_data: FormData
    _parsers: Parsers
    _fields: Mapping[str, Field]
    _spec: type[TAttrs]

    @property
    def form_data(self) -> FormData:
        """What the person sent, for ``Fields`` and ``create_fields``.

        In Django, it is the ``QueryDict`` that the parser got, which has the same
        methods for reading, except for ``multi_items``.
        """
        return self._form_data

    @property
    def parsers(self) -> Parsers:
        if not hasattr(self, "_parsers"):
            self._load_meta()
        return self._parsers

    @property
    def spec(self) -> type[TAttrs]:
        if not hasattr(self, "_spec"):
            self._load_meta()
        return self._spec

    def __init__(self, data: SubmittedForm, spec: type[TAttrs] | None = None) -> None:
        self._form_data = cast(FormData, data)
        if spec is not None:
            self._spec = spec

    def _find_spec(self) -> type[TAttrs]:
        """Get ``Book`` from ``Parser[Book]``, also if it is the parent of the class."""
        classes = [
            base for cls in type(self).__mro__ for base in get_original_bases(cls)
        ]
        for item in (getattr(self, "__orig_class__", None), *classes):
            origin, args = get_origin(item), get_args(item)
            if not (isinstance(origin, type) and issubclass(origin, BaseParser)):
                continue
            if args and not isinstance(args[0], TypeVar):
                spec: type[TAttrs] = args[0]
                return spec
        raise TypeError(f"Could not collect type information from {self.__class__!r}")

    def _load_meta(self) -> None:
        # This method cannot be part of __init__ as the __orig_class__
        # is not present at that time.
        if not hasattr(self, "_spec"):
            self._spec = self._find_spec()

        spec: Any = self._spec  # Type checkers do not know that it is hashable
        self._fields = get_form_fields(spec)
        # A key without a parser in its Annotated metadata is read as a string.
        self._parsers = {
            name: partial(run, field)
            if field.functions
            else get_form_meta(field) or str
            for name, field in self._fields.items()
        }

    def _read(
        self,
        attrs: dict[str, Any],
        name: str,
        function: Callable[[Any], Any],
        value: Any,
        error: Callable[[], str],
        is_converted: bool,
    ) -> None:
        """Set the result of the function for the value from the form.

        An empty field is not a number or a date. If the function fails with it, the
        attribute is ``None`` or left out, if the type allows that. For a text, it is a
        valid value, so the function can reject it. It is not one for a select which
        does not offer it, unless the function takes ``None``.
        """
        field = self._fields[name]
        not_chosen = (
            is_empty(value)
            and not field.takes.is_optional
            # The value to convert is not from the form if a function returned it
            and bool(field.functions) is not is_converted
            and is_not_chosen(field, value)
        )
        try:
            if not_chosen and field.can_be_empty:
                raise NotChosenError
            result = function(value)
            is_none = result is None and not has_right_type(field, None)
            if not_chosen or (is_none and is_nothing(value)):
                raise NotChosenError
            attrs[name] = result
        except Exception as err:
            if field.can_be_empty and (
                isinstance(err, NotChosenError)
                or (is_empty(value) and can_convert(field.type))
                or (is_nothing(value) and is_converted)
            ):
                if field.is_optional:
                    attrs[name] = None
                else:
                    attrs.pop(name, None)
            elif isinstance(err, ValidationError):
                raise  # The function says what is wrong
            else:
                message = get_message(field, value)
                raise _create_error(error(), {name: message}) from err

    def _try[T](
        self,
        read: Callable[[dict[str, Any], str, T], None],
        attrs: dict[str, Any],
        name: str,
        value: T,
    ) -> None:
        """Read one field. A parser can remember the error and read the others."""
        read(attrs, name, value)

    def _parse_value(self, attrs: dict[str, Any], name: str, value: Any) -> None:
        parser = self._fields[name].functions or str
        if parser is str and isinstance(value, UploadFile):
            attrs[name] = value  # It never becomes a text
            return
        self._read(
            attrs,
            name,
            self.parsers[name],
            value,
            lambda: f"Could not parse value {value!r} with parser {parser!r}.",
            is_converted=False,
        )

    def _convert_value(self, attrs: dict[str, Any], name: str, value: Any) -> None:
        field = self._fields[name]
        type_name = getattr(field.type, "__name__", field.type)
        self._read(
            attrs,
            name,
            partial(convert, field),
            value,
            lambda: f"Could not convert {value!r} in {name!r} to {type_name}.",
            is_converted=True,
        )

    def _convert(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Convert the texts by the declared types and add what browsers do not send."""
        _ = self.parsers  # Loads the fields
        result = dict(attrs)
        for name, field in self._fields.items():
            if name in result:
                self._try(self._convert_value, result, name, result[name])
            elif field.is_not_required or (value := get_missing(field)) is None:
                continue
            elif field.functions and (field.takes.is_optional or not field.is_optional):
                value = None if field.is_optional else value
                self._try(self._parse_value, result, name, value)
            else:
                result[name] = None if field.is_optional else value
        return result

    def _check(self, attrs: dict[str, Any]) -> TAttrs:
        """Check that all keys are there and that the values have the right types."""
        if not (errors := self._get_errors(attrs, {})):
            return cast(TAttrs, attrs)
        wrong = [
            # Without the value, which can be a password
            f"{name!r} is {type(attrs[name]).__name__ if name in attrs else 'missing'}"
            for name in errors
        ]
        note = f"Invalid attributes for {self.spec!r}: {', '.join(wrong)}."
        raise _create_error(note, errors)

    def _get_errors(
        self, attrs: dict[str, Any], failed: Mapping[str, ValidationError]
    ) -> dict[str, str]:
        """Get the messages for people in the order of the fields."""
        errors: dict[str, str] = {}
        for name, error in failed.items():
            errors |= error.errors or {name: error.detail}
        for name, field in self._fields.items():
            if name in failed or (field.is_not_required and name not in attrs):
                continue
            if name not in attrs or not has_right_type(field, attrs[name]):
                if name in attrs:
                    warn_about_result(name, field, attrs[name])
                errors.setdefault(name, get_message(field, attrs.get(name)))
        order = [*self._fields, *errors]
        return dict(sorted(errors.items(), key=lambda item: order.index(item[0])))

    @abstractmethod
    def parse(self) -> Any:
        raise NotImplementedError()

    @abstractmethod
    def validate(self) -> Any:
        raise NotImplementedError()


class Parser(BaseParser[TAttrs]):
    """A class for form data parsing and validation.

    Usage:

        class OrderAttrs(Attrs):
            amount: int
            deliver_on: date | None
            is_gift: bool

        @app.post("/orders")
        async def create_order(data: Parser[OrderAttrs]) -> p:
            order = data.validate()
            return p(t"Ordered {order['amount']}")

    With ``@app.get``, it reads a form with ``method="get"`` from the query. If the
    handler is also there for a ``POST`` or another method that can change something, a
    ``GET`` is an empty form.

    If something is not valid, the response is an error 400 with the messages for all
    wrong fields. To show the form again with them, use fields with ``FieldMeta``:

        @app.post("/orders")
        async def create_order(data: Parser[OrderAttrs]) -> p | Form:
            try:
                order = data.validate()
            except ValidationError as error:
                return Form(
                    *create_fields(
                        data.form_data, spec=OrderAttrs, errors=error.errors
                    ),
                    ButtonPrimary("Order"),
                    hx_post="/orders",
                )
            return p(t"Ordered {order['amount']}")

    The response has the status 200, because htmx 2 ignores the content of errors.

    The texts from the form are converted by the declared types: ``int``, ``float``,
    ``Decimal``, ``bool``, ``date``, ``datetime``, ``time``, ``UUID``, ``Literal`` and
    ``Enum``, by the value of the member or by the text that Ludic writes for it. With
    ``| None``, an empty text is ``None``, also for ``str | None``, and ``NotRequired``
    leaves the key out, except for a ``str``.

    A ``bool`` is a checkbox. Browsers send nothing for one that is not ticked, so it is
    ``False`` when it is missing, and ``NotRequired[bool]`` leaves it out. An empty
    text, ``false``, ``0``, ``off``, ``no``, ``n`` and ``f`` are ``False`` in any letter
    case, everything else is ``True``.

    ``list[str]``, ``Sequence[str]``, ``set[str]`` and ``tuple[str, ...]`` have all
    values with the same name. Browsers send nothing if none is chosen, so it is empty
    then. ``UploadFile`` from ``starlette.datastructures`` or ``fastapi`` is a file.

    An empty text from a select with ``FieldMeta(kind="select")`` means that nothing is
    chosen, unless one of the options is empty. It is ``None``, left out or an error.

    For another conversion or a check, add a function: ``Annotated[int, positive]``. It
    gets what its first parameter says: the number for ``def positive(value: int)``, all
    values for a ``list[...]``, ``False`` for a ``bool`` that is not ticked, ``None``
    for an empty field if it takes that, and the text for a ``str`` or without a type.
    More of them run one after another. If one raises a ``ValidationError``, its message
    is the one at the field. ``FieldMeta(error_message="...")`` sets the message for
    everything else. If it fails with an empty text, the types above are ``None`` or
    left out too, but for a ``str`` it is an error.

    What a function returns is finished, only its type is checked. So a function in
    ``Row`` does not run for ``Annotated[list[Row], read_rows]``, and it is an error if
    ``read_rows`` does not say what it returns, as ``json.loads``. It is one too if it
    says a type that the field can never be, such as ``-> int`` for a ``str``. For a
    parameter of a handler, the error comes when the route is added.

    In a union, such as ``int | str`` or ``Annotated[str, check_email] | Annotated[str,
    check_phone]``, the first type that takes the value wins, in the order in which they
    are written. A ``str`` without a function takes every text. With ``| None``, an
    empty text that no type takes is ``None``. If none takes another one, the message is
    the one of the first ``ValidationError``.

    Args:
        data (SubmittedForm): The form, such as ``FormData`` of Starlette or
            ``request.POST`` of Django.

    Raises:
        TypeError: The class can raise a TypeError when it was not passible
            to collect type information from generic class.
        ValidationError: The class can raise a ValidationError when parsing
            form data was not successful due to a validation error.
    """

    _failed: dict[str, ValidationError] | None = None
    """The errors of the fields while :meth:`validate` reads them."""

    @override
    def _try[T](
        self,
        read: Callable[[dict[str, Any], str, T], None],
        attrs: dict[str, Any],
        name: str,
        value: T,
    ) -> None:
        if self._failed is None:
            read(attrs, name, value)
        elif name not in self._failed:
            try:
                read(attrs, name, value)
            except ValidationError as error:
                self._failed[name] = error

    @override
    def parse(self) -> dict[str, Any]:
        """Parse the attributes and return them without checking their types.

        Values without a function are texts here, only :meth:`validate` converts them.

        The parsers used are defined in the ``Validator._parsers`` dictionary.
        Key is name of the attribute and value is the parser.

        Returns:
            dict[str, Any]: The parsed attributes.
        """
        result: dict[str, Any] = {}
        for key, value in self.form_data.items():
            if key in self.parsers:
                is_list = self._fields[key].takes.collection
                sent = self.form_data.getlist(key) if is_list else value
                self._try(self._parse_value, result, key, sent)
        return result

    @override
    def validate(self) -> TAttrs:
        """Parse, validate and return attributes.

        Returns:
            TAttrs: The validated attributes.

        Raises:
            ValidationError: If the attributes are invalid. Its ``errors`` have a
                message for every wrong field. What developers want to know is in the
                notes, which are in the traceback and not in the response.
        """
        failed: dict[str, ValidationError] = {}
        self._failed = failed
        try:
            attrs = self.parse()
            _ = self.parsers  # Loads the fields, also if the form is empty
            for name, field in self._fields.items():
                if has_more_than_text(field):
                    self._try(self._read_values, attrs, name, field)
            attrs = self._convert(attrs)
        finally:
            self._failed = None

        if not failed:
            return self._check(attrs)
        name, first = next(iter(failed.items()))
        errors = self._get_errors(attrs, failed)
        if type(first) is not ValidationError:
            first.errors = errors
            raise first
        # The function can raise the same object in every request
        is_only = errors == (first.errors or {name: first.detail})
        has_own_text = first._has_own_text
        error = ValidationError(
            first.detail if has_own_text and is_only else None, errors=errors
        )
        for item in failed.values():
            for note in getattr(item, "__notes__", ()):
                error.add_note(note)
        raise error from (first if has_own_text else first.__cause__)

    def _read_values(self, attrs: dict[str, Any], name: str, field: Field) -> None:
        values = self.form_data.getlist(name)
        if not values and is_file(field.type):
            return
        item = field.item if field.collection else field
        if is_file(item.type) and any(isinstance(value, str) for value in values):
            detail = (
                f"Could not read {name!r} as a file, the form sent a text. "
                'It needs enctype="multipart/form-data".'
            )
            # An application that catches the error does not show the detail
            warn_caller(detail, FormEncodingWarning)
            raise _create_error(detail, {name: get_message(field)})
        try:
            value: Any = read_values(item, values)
            if field.collection:
                value = field.collection(value)
            else:
                value = value[-1] if value else None
        except ValidationError:
            raise
        except Exception as err:
            raise _create_error(
                f"Could not read {name!r} as {field.type}.",
                {name: get_message(field, values)},
            ) from err
        # An empty list is a list where nothing is chosen
        if value or (value is not None and not field.can_be_empty):
            attrs[name] = value
        elif field.is_optional:
            attrs[name] = None
        else:
            attrs.pop(name, None)


def read_class(annotation: Any) -> None:
    """Read ``Book`` from ``Parser[Book]``, unless a class does it in its own way."""
    cls: Any = get_origin(annotation) or annotation
    if (
        isinstance(cls, type)
        and issubclass(cls, BaseParser)
        and cls.__init__ is BaseParser.__init__
        and cls.validate in (Parser.validate, ListParser.validate)
    ):
        _ = annotation(FormData()).parsers


class ListParser(BaseParser[TAttrs]):
    """Reads a form with many rows, with names such as ``name:id:1``.

    It converts the texts like :class:`Parser`, but it does not read lists.
    """

    @override
    def parse(self) -> list[dict[str, Any]]:
        """Parse a list of attributes and return them without checking their types.

        Values without a function are texts here, only :meth:`validate` converts them.

        The parsers used are defined in the ``Validator._parsers`` dictionary.
        Key is name of the attribute and value is the parser.

        Returns:
            list[dict[str, Any]]: The parsed attributes.
        """
        result: dict[str, dict[str, Any]] = {}
        for compound_key, value in self.form_data.items():
            try:
                key, id_name, id_value = compound_key.split(":", 2)
            except ValueError:
                raise ValidationError(
                    "All keys in a list must contain a unique identifier."
                )
            if key not in self.parsers:
                continue
            if id_name not in self.parsers and not id_name.startswith("_"):
                raise ValidationError(f"Unknown identifier {id_name!r}.")

            try:
                if id_value not in result:
                    has_name = not id_name.startswith("_")
                    result[id_value] = (
                        {id_name: self.parsers[id_name](id_value)} if has_name else {}
                    )
            except ValidationError:
                raise
            except Exception as e:
                raise _create_error(
                    f"Could not parse value {id_value!r} with parser "
                    f"{self._fields[id_name].functions or str!r}.",
                    {id_name: get_message(self._fields[id_name], id_value)},
                ) from e
            row = result[id_value]
            if (key, value) != (id_name, id_value) or key not in row:
                self._parse_value(row, key, value)
        return list(result.values())

    # ``TAttrs`` is covariant and a list is not, but the list is always a new one.
    @override
    def validate(self) -> list[TAttrs]:  # ty: ignore[invalid-generic-class]
        """Parse, validate and return attributes in a list.

        Returns:
            list[TAttrs]: The validated attributes.

        Raises:
            ValidationError: If the attributes are invalid.
        """
        result = []
        for attrs in self.parse():
            result.append(self._check(self._convert(attrs)))
        return result
