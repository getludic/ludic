import warnings
from abc import ABCMeta, abstractmethod
from collections.abc import Callable, Mapping
from functools import partial
from types import get_original_bases
from typing import Any, Generic, TypeVar, cast, get_args, get_origin, override

from starlette.datastructures import FormData

from ludic.annotations import Field, get_fields, is_plain
from ludic.checks import FormEncodingWarning, warn_caller
from ludic.types import TAttrs

from .conversions import (
    can_convert,
    convert,
    get_checked,
    get_item,
    get_message,
    has_more_than_text,
    is_empty,
    is_file,
    is_not_chosen,
    read_values,
)
from .exceptions import BadRequestError


def check_type[T](
    value: object, expected_type: type[T], *args: Any, **kwargs: Any
) -> T:
    """Check the value with typeguard, if it is installed.

    It is imported when the first form is validated, because importing it takes
    longer than importing the rest of Ludic.
    """
    try:
        import typeguard
    except ImportError:
        warnings.warn(
            "You need to install typeguard to use the experimental ludic.web.parsers "
            "module. You can also use the 'pip install \"ludic[full]\"' command.",
            stacklevel=2,
        )
        return value  # type: ignore[return-value]  # ty: ignore[invalid-explicit-return]
    result: T = typeguard.check_type(value, expected_type, *args, **kwargs)
    return result


def _get_type_check_error() -> type[Exception]:
    try:
        from typeguard import TypeCheckError
    except ImportError:
        return TypeError
    return TypeCheckError


def __getattr__(name: str) -> Any:
    if name == "TypeCheckError":
        return _get_type_check_error()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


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
            it is the first message in ``errors``.
        errors (Mapping[str, str]): Messages for the person, by the names of the fields.
    """

    errors: Mapping[str, str]

    def __init__(
        self, detail: str | None = None, *, errors: Mapping[str, str] | None = None
    ) -> None:
        self.errors = dict(errors or {})
        if detail is None:
            detail = next(iter(self.errors.values()), "Bad Request")
        super().__init__(detail=detail)


def _has_right_type(attrs: Mapping[str, Any], name: str, field: Field) -> bool:
    if name not in attrs:
        return field.is_not_required
    if attrs[name] is None and field.is_optional:
        return True
    try:
        check_type(get_checked(field, attrs[name]), field.type)
    except _get_type_check_error():
        return False
    return True


class BaseParser(Generic[TAttrs], metaclass=ABCMeta):
    _form_data: FormData
    _parsers: Parsers
    _fields: Mapping[str, Field]
    _spec: type[TAttrs]

    @property
    def form_data(self) -> FormData:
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

    def __init__(self, data: FormData, spec: type[TAttrs] | None = None) -> None:
        self._form_data = data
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
        self._fields = get_fields(spec)
        # A key without a parser in its Annotated metadata is read as a string.
        self._parsers = {
            name: field.function or str for name, field in self._fields.items()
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
        does not offer it.
        """
        field = self._fields[name]
        not_chosen = (
            is_empty(value)
            # The value to convert is not from the form if a function returned it
            and is_plain(field.function) is is_converted
            and is_not_chosen(field, value)
        )
        try:
            if not_chosen and field.can_be_empty:
                raise ValueError("Nothing is chosen")
            result = function(value)
            if not_chosen:
                raise ValueError("Nothing is chosen")
            attrs[name] = result
        except Exception as err:
            if field.can_be_empty and (
                not_chosen or (is_empty(value) and can_convert(field.type))
            ):
                if field.is_optional:
                    attrs[name] = None
                else:
                    attrs.pop(name, None)
            elif isinstance(err, ValidationError):
                raise  # The function says what is wrong
            else:
                message = get_message(field, value)
                raise ValidationError(error(), errors={name: message}) from err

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
        parser = self.parsers[name]
        self._read(
            attrs,
            name,
            parser,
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
        """Convert the texts by the declared types and add checkboxes not ticked."""
        _ = self.parsers  # Loads the fields
        result = dict(attrs)
        for name, field in self._fields.items():
            if name in result:
                self._try(self._convert_value, result, name, result[name])
            elif (
                # Browsers send nothing for it
                field.type is bool
                and is_plain(field.function)
                and not field.is_not_required
            ):
                result[name] = None if field.is_optional else False
        return result

    def _check(self, attrs: dict[str, Any]) -> TAttrs:
        """Check that all keys are there and that the values have the right types."""
        checked = {
            name: get_checked(self._fields[name], value)
            if name in self._fields
            else value
            for name, value in attrs.items()
        }
        try:
            check_type(checked, self.spec)
        except _get_type_check_error() as err:
            raise ValidationError(f"Invalid attributes for {self.spec!r}: {err}.")
        return cast(TAttrs, attrs)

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

    If something is not valid, the response is an error 400 for developers. To show the
    form again with a message at every wrong field, use fields with ``FieldMeta``:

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

    ``list[str]`` has all values with the same name, and ``UploadFile`` from
    ``starlette.datastructures`` or ``fastapi`` is a file. Browsers send nothing for a
    list where nothing is chosen, so it is ``[]`` when it is missing.

    An empty text from a select with ``FieldMeta(kind="select")`` means that nothing is
    chosen, unless one of the options is empty. It is ``None``, left out or an error.

    For another conversion or a check, add a function: ``Annotated[int, parse_amount]``.
    If it raises a ``ValidationError``, its message is the response, and also the
    message at the field. ``FieldMeta(error_message="...")`` sets the message for
    everything else, for example in another language. If it fails with an empty
    text, the types above are ``None`` or left out too, but for a ``str`` it is an
    error.

    Args:
        data (FormData): Form data to be parsed and validated.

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
                self._try(self._parse_value, result, key, value)
        return result

    @override
    def validate(self) -> TAttrs:
        """Parse, validate and return attributes.

        Returns:
            TAttrs: The validated attributes.

        Raises:
            ValidationError: If the attributes are invalid. Its ``errors`` have a
                message for every wrong field, and ``detail`` is about the first one.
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

        first = next(iter(failed.values()), None)
        if first is None:
            try:
                return self._check(attrs)
            except ValidationError as error:
                first = error
        errors = self._get_errors(attrs, failed)
        if type(first) is ValidationError:
            # The function can raise the same object in every request
            raise ValidationError(first.detail, errors=errors) from first
        first.errors = errors
        raise first

    def _get_errors(
        self, attrs: dict[str, Any], failed: Mapping[str, ValidationError]
    ) -> dict[str, str]:
        """Get the messages for people in the order of the fields."""
        errors: dict[str, str] = {}
        for name, error in failed.items():
            errors |= error.errors or {name: error.detail}
        for name, field in self._fields.items():
            if name not in failed and not _has_right_type(attrs, name, field):
                errors.setdefault(name, get_message(field, attrs.get(name)))
        order = [*self._fields, *errors]
        return dict(sorted(errors.items(), key=lambda item: order.index(item[0])))

    def _read_values(self, attrs: dict[str, Any], name: str, field: Field) -> None:
        values = self.form_data.getlist(name)
        if not values and is_file(field.type):
            return
        if is_file(get_item(field).type) and any(
            isinstance(value, str) for value in values
        ):
            detail = (
                f"Could not read {name!r} as a file, the form sent a text. "
                'It needs enctype="multipart/form-data".'
            )
            # An application that catches the error does not show the detail
            warn_caller(detail, FormEncodingWarning)
            raise ValidationError(detail, errors={name: get_message(field)})
        try:
            value = read_values(field, values)
        except ValidationError:
            raise
        except Exception as err:
            raise ValidationError(
                f"Could not read {name!r} as {field.type}.",
                errors={name: get_message(field, values)},
            ) from err
        # An empty list is a list where nothing is chosen
        if value or (value is not None and not field.can_be_empty):
            attrs[name] = value
        elif field.is_optional:
            attrs[name] = None
        else:
            attrs.pop(name, None)


class ListParser(BaseParser[TAttrs]):
    """Reads a form with many rows, with names such as ``name:id:1``.

    It converts the texts like :class:`Parser`, but it does not read lists and files.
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
                result.setdefault(
                    id_value,
                    {id_name: self.parsers.get(id_name, str)(id_value)}
                    if not id_name.startswith("_")
                    else {},
                )
            except ValidationError:
                raise
            except Exception as e:
                raise ValidationError(
                    f"Could not parse value {id_value!r} with parser "
                    f"{self.parsers.get(id_name, str)!r}."
                ) from e
            self._parse_value(result[id_value], key, value)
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
