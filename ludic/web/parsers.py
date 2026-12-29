import warnings
from abc import ABCMeta, abstractmethod
from collections.abc import Callable
from functools import partial
from types import NoneType, UnionType
from typing import (
    Annotated,
    Any,
    Generic,
    NotRequired,
    Protocol,
    Required,
    TypeVar,
    Union,
    get_args,
    get_origin,
    get_type_hints,
    override,
)

from starlette.datastructures import FormData

from ludic.types import TAttrs

from .exceptions import BadRequestError

T = TypeVar("T")


class CheckTypeProtocol(Protocol):
    def __call__(
        self, value: object, expected_type: type[T], *args: Any, **kwargs: Any
    ) -> T:
        pass


check_type: CheckTypeProtocol
TypeCheckError: type[Exception]

try:
    from typeguard import TypeCheckError, check_type
except ImportError:

    def check_type(
        value: object, expected_type: type[T], *args: Any, **kwargs: Any
    ) -> T:
        warnings.warn(
            "You need to install typeguard to use the experimental ludic.web.parsers "
            "module. You can also use the 'pip install \"ludic[full]\"' command.",
            stacklevel=2,
        )
        return value  # type: ignore[return-value]

    TypeCheckError = TypeError

Parsers = dict[str, Callable[[Any], Any]]


class ValidationError(BadRequestError):
    def __init__(self, detail: str) -> None:
        super().__init__(detail=detail)


def _only_describes(function: Any) -> bool:
    """Check if it is ``FieldMeta`` or ``ColumnMeta`` that has nothing to run.

    A subclass can have its own method, which is a function like any other.
    """
    metas = filter(callable, (function, getattr(function, "kind", None)))
    return all(
        getattr(meta, "parser", str) is None
        and getattr(getattr(type(meta), name, None), "__module__", None)
        in ("ludic.catalog.forms", "ludic.catalog.tables")
        for meta in metas
        for name in ("parse", "__call__")
    )


def _parse_unless_empty(function: Callable[[Any], Any], value: Any) -> Any:
    """Run the function of an optional field, for which browsers send an empty text."""
    if value == "":
        return value
    try:
        return function(value)
    except ValidationError:
        raise
    except Exception as e:
        raise ValidationError(
            f"Could not parse value {value!r} with parser {function!r}."
        ) from e


def _get_parser(hint: Any) -> Callable[[Any], Any]:
    """Get the function of a field, also from inside of ``NotRequired`` and ``| None``.

    A function around them, as in ``Annotated[str | None, function]``, gets every text.
    """
    annotation, is_optional = hint, False
    while True:
        origin, args = get_origin(annotation), get_args(annotation)
        if origin is Annotated:
            annotation, *metadata = args
            for function in filter(callable, metadata):
                if not _only_describes(function):
                    if is_optional:
                        return partial(_parse_unless_empty, function)
                    return function
        elif origin in (NotRequired, Required):
            is_optional |= origin is NotRequired
            (annotation,) = args
        elif origin in (Union, UnionType) and len(args) == 2 and NoneType in args:
            is_optional = True
            annotation = args[0] if args[1] is NoneType else args[1]
        else:
            break
    # A key without a parser in its Annotated metadata is read as a string.
    return next(filter(callable, getattr(hint, "__metadata__", ())), str)


class BaseParser(Generic[TAttrs], metaclass=ABCMeta):
    _form_data: FormData
    _parsers: Parsers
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
        self._parsers = {name: _get_parser(hint) for name, hint in hints.items()}

    def _validate(self, attrs: dict[str, Any]) -> TAttrs:
        try:
            return check_type(attrs, self.spec)
        except TypeCheckError as err:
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

        @api.post("/entities")
        def create_entity(data: Validator[EntityAttrs]) -> form:
            attrs = data.validate()
            return form(...)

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
        """Parse the attributes and return them.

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
        """Parse a list of attributes and return them.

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

            result.setdefault(
                id_value,
                {id_name: self.parsers.get(id_name, str)(id_value)}
                if not id_name.startswith("_")
                else {},
            )
            try:
                result[id_value][key] = self.parsers[key](value)
            except Exception as e:
                raise ValidationError(
                    f"Could not parse value {value!r} with parser "
                    f"{self.parsers[key]!r}."
                ) from e
        return list(result.values())

    @override
    def validate(self) -> list[TAttrs]:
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
