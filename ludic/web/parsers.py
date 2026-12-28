import warnings
from abc import ABCMeta, abstractmethod
from collections.abc import Callable
from typing import Any, Generic, get_args, get_type_hints, override

from starlette.datastructures import FormData

from ludic.types import TAttrs

from .conversions import Field, is_plain, read_field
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
    def __init__(self, detail: str) -> None:
        super().__init__(detail=detail)


class BaseParser(Generic[TAttrs], metaclass=ABCMeta):
    _form_data: FormData
    _parsers: Parsers
    _fields: dict[str, Field]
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

    def _load_meta(self) -> None:
        # This method cannot be part of __init__ as the __orig_class__
        # is not present at that time.
        if (
            not hasattr(self, "_spec")
            and (orig_class := getattr(self, "__orig_class__", None))
            and (bases := get_args(orig_class))
        ):
            self._spec = bases[0]
        else:
            raise TypeError(
                f"Could not collect type information from {self.__class__!r}"
            )

        hints = get_type_hints(self._spec, include_extras=True)
        self._fields = {name: read_field(hint) for name, hint in hints.items()}
        # A key without a parser in its Annotated metadata is read as a string.
        self._parsers = {
            name: field.function or str for name, field in self._fields.items()
        }

    def _convert(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Convert the texts by the declared types and add checkboxes not ticked."""
        _ = self.parsers  # Loads the fields
        result = dict(attrs)
        for name, field in self._fields.items():
            if name in result:
                try:
                    result[name] = field.convert(result[name])
                except Exception as err:
                    raise ValidationError(
                        f"Could not convert {result[name]!r} in {name!r} to "
                        f"{field.type.__name__}."
                    ) from err
            elif (
                # Browsers send nothing for it
                field.type is bool
                and is_plain(field.function)
                and not field.is_not_required
                and name not in getattr(self._spec, "__optional_keys__", ())
            ):
                result[name] = None if field.is_optional else False
        return result

    def _validate(self, attrs: dict[str, Any]) -> TAttrs:
        attrs = self._convert(attrs)
        try:
            return check_type(attrs, self.spec)
        except _get_type_check_error() as err:
            raise ValidationError(f"Invalid attributes for {self.spec!r}: {err}.")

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

    The texts from the form are converted by the declared types: ``int``, ``float``,
    ``Decimal``, ``bool``, ``date``, ``datetime``, ``time`` and ``UUID``. With
    ``| None``, an empty text is ``None``.

    A ``bool`` is a checkbox. Browsers send nothing for one that is not ticked, so it is
    ``False`` when it is missing, and ``NotRequired[bool]`` leaves it out. An empty
    text, ``false``, ``0`` and ``off`` are ``False``, everything else is ``True``.

    For another conversion or a check, add a function: ``Annotated[int, parse_amount]``.

    Args:
        data (FormData): Form data to be parsed and validated.

    Raises:
        TypeError: The class can raise a TypeError when it was not passible
            to collect type information from generic class.
        ValidationError: The class can raise a ValidationError when parsing
            form data was not successful due to a validation error.
    """

    @override
    def parse(self) -> dict[str, Any]:
        """Parse the attributes and return them without checking their types.

        Values without a function are texts here, only :meth:`validate` converts them.

        The parsers used are defined in the ``Validator._parsers`` dictionary.
        Key is name of the attribute and value is the parser.

        Returns:
            dict[str, Any]: The parsed attributes.
        """
        result = {}
        for key, value in self.form_data.items():
            if key in self.parsers:
                try:
                    result[key] = self.parsers[key](value)
                except Exception as e:
                    raise ValidationError(
                        f"Could not parse value {value!r} with parser "
                        f"{self.parsers[key]!r}."
                    ) from e
        return result

    @override
    def validate(self) -> TAttrs:
        """Parse, validate and return attributes.

        Returns:
            TAttrs: The validated attributes.

        Raises:
            ValidationError: If the attributes are invalid.
        """
        attrs = self.parse()
        return self._validate(attrs)


class ListParser(BaseParser[TAttrs]):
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

            try:
                result.setdefault(
                    id_value,
                    {id_name: self.parsers.get(id_name, str)(id_value)}
                    if not id_name.startswith("_")
                    else {},
                )
            except Exception as e:
                raise ValidationError(
                    f"Could not parse value {id_value!r} with parser "
                    f"{self.parsers.get(id_name, str)!r}."
                ) from e
            try:
                result[id_value][key] = self.parsers[key](value)
            except Exception as e:
                raise ValidationError(
                    f"Could not parse value {value!r} with parser "
                    f"{self.parsers[key]!r}."
                ) from e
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
            result.append(self._validate(attrs))
        return result
