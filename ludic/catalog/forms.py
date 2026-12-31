"""Forms and their fields, also created from a class."""

import json
import re
from collections.abc import Callable, Container, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, time
from decimal import Decimal
from enum import Enum
from itertools import groupby
from string.templatelib import Template
from typing import (
    Any,
    ClassVar,
    Literal,
    Never,
    NotRequired,
    TypeAlias,
    Unpack,
    cast,
    get_args,
    overload,
    override,
)

from ludic.annotations import FALSE_TEXTS, TRUE_TEXTS, Field, get_fields, is_true
from ludic.attrs import (
    Attrs,
    AttrText,
    InputAttrs,
    InputType,
    OptionAttrs,
    SelectAttrs,
    TextAreaAttrs,
    _FormAttrs,
    _InputAttrs,
    _OptionAttrs,
    _SelectAttrs,
    _TextAreaAttrs,
    _UntypedInputAttrs,
)
from ludic.base import BaseElement
from ludic.catalog.typography import Paragraph
from ludic.checks import (
    MissingFieldWarning,
    SubmittedText,
    check_passed_on,
    warn_caller,
)
from ludic.components import Blank, Component, _get_list
from ludic.format import format_attr_value
from ludic.html import (
    div,
    form,
    input,
    label,
    li,
    optgroup,
    option,
    p,
    select,
    style,
    textarea,
)
from ludic.types import (
    AnyChildren,
    ComplexChildren,
    JavaScript,
    Nested,
    NoChildren,
    PrimitiveChildren,
    TAttrs,
    TChildren,
)
from ludic.utils import get_spec_metadata

from . import shared
from .lists import Item, _get_items
from .utils import get_heading, get_text

DEFAULT_FIELD_PARSERS: Mapping[str, Callable[[Any], PrimitiveChildren]] = {
    "checkbox": lambda value: True if value == "on" else False,
}


_INPUT_TYPES: tuple[str, ...] = get_args(InputType)
_FIELD_TYPES = (*_INPUT_TYPES, "select", "textarea")


def _check_word(name: str, key: str, value: Any, words: tuple[str, ...]) -> None:
    """Browsers show a text field for a wrong type, so nobody would notice it."""
    if value not in words:
        texts = ", ".join(map(repr, words))
        raise ValueError(f"{name} got {key}={value!r}. It can be {texts}.")


class SelectMetaAttrs(SelectAttrs):
    options: Sequence[OptionAttrs | Mapping[str, Any]]


@dataclass
class FieldMeta:
    """Class to be used in attributes annotations to create form fields.

    Example:

        def parse_email(email: str) -> str:
            if len(email.split("@")) != 2:
                raise ValidationError("Invalid email")
            return email

        class CustomerAttrs(Attrs):
            id: str
            name: Annotated[
                str,
                FieldMeta(label="Email", parser=parse_email),
            ]

    With ``label=None``, the field has no visible label, like the fields in the rows
    of ``create_rows``. Screen readers then get its name from ``aria_label``, which is
    the ``placeholder`` or the name of the attribute. Set another one in ``attrs``, or
    hide a field that is only decorative with ``attrs={"aria_hidden": "true"}``.

    Browsers show an empty field for a value that does not fit to the ``type``, and
    saving the form then deletes the value:

    - ``datetime-local`` and ``time`` have no time zone, so convert the value to the
      zone of the user and remove it with ``replace(tzinfo=None)``.
    - ``month`` and ``week`` need a text such as ``2026-01`` and ``2026-W01``.

    A field with ``type="file"`` never shows a value. :class:`Form` sets the
    ``enctype`` that it needs. Set ``enctype="multipart/form-data"`` in other forms,
    otherwise browsers send only the name of the file.

    An empty ``range`` or ``color`` still sends a value. A ``range`` is from 0 to 100,
    set ``min`` and ``max`` in ``attrs``. A ``number`` accepts only whole steps from its
    value. A ``float`` or a ``Decimal`` has the step ``any``.

    The ``value`` of an option in ``attrs`` can also be a number, a ``UUID``, a member
    of an enum or a ``bool``. A ``bool`` finds options such as ``"yes"`` and ``"no"``
    too.

    ``options={"s": "Small", "m": "Medium"}`` or ``options=["S", "M"]`` make a select,
    and radio buttons with ``type="radio"``. A list can also have pairs of a value and
    a text, and ``Option("Large", value="l", disabled=True)``. A dictionary or a list
    in a dictionary is a group in a select: ``{"Shoes": {"41": "41 EU"}}``.
    The ``placeholder`` of a select is the text of its empty option.

    ``type`` can also be "textarea", "checkbox" or "select", which is the same as this
    ``kind``, and a ``kind`` such as "email" or "hidden" is the same as this ``type``.

    ``error_message`` is the text for the person if the value is missing or wrong, for
    example in another language. The message of a ``ValidationError`` from ``parser``
    wins over it.
    """

    _is_ludic_field: ClassVar = True  # See ``ludic.annotations.get_form_meta``
    _is_ludic_meta: ClassVar = True  # See ``ludic.annotations.get_functions``

    label: str | Literal["auto"] | None = "auto"
    kind: InputType | Literal["input", "select", "textarea"] = "input"
    type: InputType | Literal["select", "textarea"] = "text"
    attrs: InputAttrs | TextAreaAttrs | SelectMetaAttrs | None = None
    parser: Callable[[Any], Any] | None = None
    error_message: str | None = None
    options: _Options | None = None

    def __post_init__(self) -> None:
        name = type(self).__name__
        _check_word(name, "kind", self.kind, ("input", *_FIELD_TYPES))
        if self.kind not in ("input", "textarea", "checkbox", "select"):
            self.type, self.kind = cast(InputType, self.kind), "input"
        _check_word(name, "type", self.type, _FIELD_TYPES)
        if self.options is not None:
            if not isinstance(self.options, Mapping):
                self.options = [*self.options]
            options = [*_read_options(self.options)]
            self.attrs = cast(Any, {**(self.attrs or {}), "options": options})
            self.kind = "select"
        elif self.type == "radio" and "options" in (self.attrs or {}):
            self.kind = "select"
        elif self.kind == "input" and self.type in ("textarea", "checkbox", "select"):
            self.kind = self.type

    def format(self, key: str, value: Any) -> BaseElement:
        attrs: dict[str, Any] = {} if self.attrs is None else dict(self.attrs)
        attrs["name"] = key
        # A radio button with a value is one of several that somebody writes by hand
        if self.type in ("select", "radio") and not {"options", "value"} & attrs.keys():
            raise TypeError(
                f"The field {key!r} with type={self.type!r} needs its options, such "
                'as options=["S", "M", "L"].'
            )

        if self.label == "auto":
            attrs["label"] = get_heading(key)
        elif self.label:
            attrs["label"] = self.label
        elif self._needs_aria_label(attrs):
            # The names of the fields in rows look like "active:id:1"
            name = get_heading(key.partition(":")[0])
            attrs["aria_label"] = attrs.get("placeholder") or name

        match self.kind:
            case "checkbox":
                return InputField(checked=bool(value), type="checkbox", **attrs)
            case "select":
                return self._create_select(value, attrs)
            case "textarea":
                # The text of a textarea is its child, there is no "value" attribute.
                return TextAreaField(*(() if value is None else (value,)), **attrs)
        return self._create_input(value, attrs)

    def _create_select(self, value: Any, attrs: dict[str, Any]) -> BaseElement:
        hint, options = attrs.pop("placeholder", None), attrs.pop("options", [])
        if self.type == "radio":
            return ChoiceField(choices=_create_options(options, value), **attrs)
        if any(isinstance(option.get("label"), Item) for option in options):
            raise TypeError("A select has only texts. An Item needs type='radio'.")
        if hint and not _is_list(attrs):
            if all(option.get("value") != "" for option in options):
                options = [{"value": "", "label": hint}, *options]
        return SelectField(*_create_options(options, value, hint), **attrs)

    def _create_input(self, value: Any, attrs: dict[str, Any]) -> BaseElement:
        if self.type == "file":
            return InputField(type="file", **attrs)
        if self.type in ("number", "range") and isinstance(value, float | Decimal):
            attrs.setdefault("step", "any")
        text = attrs.pop("value", self._format_input_value(value))
        return InputField(value=text, type=cast(InputType, self.type), **attrs)

    def _format_input_value(self, value: Any) -> Any:
        """Write the value so that browsers accept it for the type of the input."""
        match self.type, value:
            case _, bool():
                # A boolean attribute would lose the value, so write it as a text.
                return str(value)
            case "date", datetime():
                return value.date()
            case ("datetime-local", datetime()) | ("time", time()):
                # Browsers do not know microseconds.
                unit = "milliseconds" if value.microsecond else "seconds"
                return value.isoformat(timespec=unit)
        return value

    def _needs_aria_label(self, attrs: Mapping[str, Any]) -> bool:
        """Check if nothing says how screen readers should call the field."""
        if "hidden" in (self.type, attrs.get("type")) or self.type == "radio":
            return False  # Each radio button has its own text
        names = {key.replace("_", "-") for key in attrs}
        return names.isdisjoint(
            ("label", "aria-label", "aria-labelledby", "aria-hidden", "title", "hidden")
        )

    def parse(self, value: Any) -> Any:
        if self.parser:
            return self.parser(value)
        elif self.kind == "checkbox" and self.attrs:
            # A ticked checkbox submits its own value, if it has one, instead of "on".
            return value in ("on", dict(self.attrs).get("value"))
        else:
            return DEFAULT_FIELD_PARSERS.get(self.kind, str)(value)

    def __call__(self, value: Any) -> Any:
        return self.parse(value)


class _FieldAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """Shared attributes between custom form fields."""

    label: T | N
    error: T | N
    """What is wrong with the value, shown under the field."""


class FieldAttrsOf[T: AttrText](_FieldAttrs[T, Never], total=False):
    """Shared attributes between custom form fields."""


class FieldAttrs(FieldAttrsOf[str], total=False):
    """Shared attributes between custom form fields."""


class _InputFieldAttrs[T: AttrText, N: Literal[None]](
    _FieldAttrs[T, N], _InputAttrs[T, N]
):
    """Attributes of the component ``InputField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """


class InputFieldAttrsOf[T: AttrText](_InputFieldAttrs[T, Never]):
    """Attributes of the component ``InputField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """


class InputFieldAttrs(InputFieldAttrsOf[str]):
    """Attributes of the component ``InputField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """


class _SelectFieldAttrs[T: AttrText, N: Literal[None]](
    _FieldAttrs[T, N], _SelectAttrs[T, N]
):
    """Attributes of the component ``SelectField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`SelectAttrs`.
    """


class SelectFieldAttrsOf[T: AttrText](_SelectFieldAttrs[T, Never]):
    """Attributes of the component ``SelectField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`SelectAttrs`.
    """


class SelectFieldAttrs(SelectFieldAttrsOf[str]):
    """Attributes of the component ``SelectField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`SelectAttrs`.
    """


class _TextAreaFieldAttrs[T: AttrText, N: Literal[None]](
    _FieldAttrs[T, N], _TextAreaAttrs[T, N]
):
    """Attributes of the component ``TextAreaField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`TextAreaAttrs`.
    """


class TextAreaFieldAttrsOf[T: AttrText](_TextAreaFieldAttrs[T, Never]):
    """Attributes of the component ``TextAreaField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`TextAreaAttrs`.
    """


class TextAreaFieldAttrs(TextAreaFieldAttrsOf[str]):
    """Attributes of the component ``TextAreaField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`TextAreaAttrs`.
    """


_SHORT_TYPES = ("number", "date", "time", "month", "week")


def _get_rows(theme: Any) -> Any:
    """Get the rules of a box with its text next to it, also if it has more lines."""
    is_old = theme.look == "1.6"
    types = "[type=checkbox]" if is_old else ":is([type=checkbox], [type=radio])"
    rows = (
        ".form-field:has(> label + input[type=checkbox])",
        f".choice-field:has(> input{types})",
    )
    return {
        rows: {
            "display": "grid",
            "grid-template-columns": "auto 1fr",
            "column-gap": theme.sizes.xxs,
        },
        tuple(f"{row} > input" for row in rows): {
            "grid-area": "1 / 1",
            "margin-block": shared.get_checkbox_margin(theme),
        },
        tuple(f"{row} > label" for row in rows): {
            "grid-area": "1 / 2",
            "margin": "0",
            "font-weight": "normal",
        },
        f"{rows[0]} > .form-error": {"grid-column": "1 / -1"},
    }


def _get_radio(theme: Any) -> Any:
    """Get the rules of a radio button, which was away from the edge in 1.6."""
    radio = ".form-field input[type=radio]"
    if theme.look != "1.6":
        return {radio: shared.get_checkbox(theme)}
    return {
        radio: {
            **shared.get_checkbox(theme),
            "vertical-align": "middle",
            "margin-inline": theme.sizes.m,
        },
        f"{radio} + label": {
            "display": "inline-block",
            # The rest of the line is the input with its margins
            "max-inline-size": f"calc(100% - 4 * {theme.sizes.m})",
            "min-height": theme.sizes.m,
            "vertical-align": "top",
            "font-weight": "normal",
            "margin-block": "0",
        },
    }


class FormField(Component[TChildren, TAttrs]):
    """Base class for form fields."""

    classes = ["form-field"]
    styles = style.use(
        lambda theme: {
            ".form-field label": shared.get_label(theme),
            ".form-field": {"max-inline-size": shared.get_form_width(theme)},
            **shared.get_fields(theme, ".form-field "),
            ".form-field input[type=range]": {
                "inline-size": "100%",
                "height": shared.get_control_size(theme),
            },
            ".form-field input[type=checkbox]": shared.get_checkbox(theme),
            **_get_rows(theme),
            ".form-error": {
                **shared.get_error(theme),
                "margin-block": f"{theme.sizes.xxs} 0",
            },
            ".box.invert .form-error": {
                "color": "inherit",
            },
        }
    )

    def _attrs_with_id(self, cls: type[BaseElement]) -> dict[str, Any]:
        """Get the attributes of the element, its default ``id`` is the field name."""
        attrs = self.attrs_for(cls)
        if "name" in attrs and not attrs.get("id"):
            attrs["id"] = attrs["name"]
        return attrs

    def create_label(self, text: PrimitiveChildren, for_: str = "") -> label:
        return label(text, for_=for_ or None)

    def _get_size(self, is_short: bool) -> list[str]:
        """Get the class of a field that a phone shows next to another one."""
        text = label(cast(Any, self.attrs).get("label")).text
        return ["short-field"] if is_short and len(text) <= 26 else []

    def _create_parts(self, element: Any) -> list[ComplexChildren]:
        """Create the label, the element with the other attributes and the error."""
        attrs = self._attrs_with_id(element)
        own: Mapping[str, Any] = self.attrs
        text, id = own.get("label"), attrs.get("id", "")
        labels = [self.create_label(text=text, for_=id)] if text else []
        error = self._create_error(attrs, id)  # Before the element, which points to it
        return [*labels, element(*self.children, **attrs), *error]

    def _create_error(self, attrs: dict[str, Any], id: Any) -> list[ComplexChildren]:
        """Create the text of the error and connect the attributes with it."""
        attributes: Mapping[str, Any] = self.attrs
        if not (error := attributes.get("error")):
            return []
        attrs["aria_invalid"] = "true"
        if not id:
            return [p(error, classes=["form-error"])]

        error_id = f"{format_attr_value('id', id)}-error"
        own = format_attr_value("aria-describedby", attrs.get("aria_describedby"))
        attrs["aria_describedby"] = f"{own} {error_id}".strip()
        return [p(error, id=error_id, classes=["form-error"])]


class InputField(FormField[NoChildren, InputFieldAttrs]):
    """Represents the HTML ``input`` element with an optional ``label`` element.

    Example:

        InputField(label="Name", name="name", required=True)

    It makes this HTML:

        <div class="form-field">
          <label for="name">Name</label>
          <input name="name" required="required" id="name">
        </div>

    ``error="Enter a name."`` shows a message under the field. All other attributes
    except ``label`` go to the ``input``, also ``class_``, ``type`` and ``hx_get``. The
    ``id`` is the ``name`` if you do not set another one.

    With ``type="hidden"``, it is only the ``input``, without the ``id``, the label and
    the error, because nobody would see what they belong to.
    """

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_InputFieldAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div | Blank[input]:
        if (type_ := self.attrs.get("type")) and type_ not in _INPUT_TYPES:
            name = format_attr_value("type", type_).lower()
            _check_word(type(self).__name__, "type", name, _INPUT_TYPES)
        if type_ == "hidden":
            attrs = self.attrs_for(input)
            attrs.pop("required", None)
            return Blank(input(**attrs))  # Without the class of a field
        is_short = type_ in _SHORT_TYPES
        return div(*self._create_parts(input), classes=self._get_size(is_short))


class Option(Component[AnyChildren, OptionAttrs]):
    """Represents the HTML ``option`` element."""

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_OptionAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> option:
        return option(*self.children, **self.attrs)


_Choice: TypeAlias = str | tuple[str, AnyChildren] | Option | option
_Group: TypeAlias = Mapping[str, AnyChildren] | Sequence[_Choice]
# Not Iterable[_Choice], because mypy would read {"": "Any", **others} as one
_Options: TypeAlias = (
    Mapping[str, AnyChildren | _Group] | Sequence[_Choice] | Iterator[_Choice]
)


class SelectField(FormField[Option | optgroup, SelectFieldAttrs]):
    """Represents the HTML ``select`` element with an optional ``label`` element.

    Example:

        SelectField(
            Option("Red", value="r"),
            Option("Blue", value="b", selected=True),
            label="Color",
            name="color",
        )

    It makes this HTML:

        <div class="short-field form-field">
          <label for="color">Color</label>
          <select name="color" id="color">
            <option value="r">Red</option>
            <option value="b" selected="selected">Blue</option>
          </select>
        </div>

    All attributes except ``label`` and ``error`` go to the ``select``. The ``id`` is
    the ``name`` if you do not set another one.
    """

    _field_name = "select"

    def __init__(
        self,
        *children: Nested[Option | optgroup | None],
        **attrs: Unpack[_SelectFieldAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        groups = (x.children if isinstance(x, optgroup) else [x] for x in self.children)
        texts = (option(x).text for group in groups for x in group)
        is_short = not _is_list(self.attrs) and all(len(x) <= 20 for x in texts)
        return div(*self._create_parts(select), classes=self._get_size(is_short))


class _ChoiceFieldAttrs[T: AttrText, N: Literal[None]](
    _FieldAttrs[T, N], _InputAttrs[T, N]
):
    """Attributes of the component ``ChoiceField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """

    choices: Sequence[tuple[str, AnyChildren] | Option]
    selected: NotRequired[str | N]
    # Each choice has its own. ``selected`` says which one is chosen.
    value: NotRequired[Never | N]  # type: ignore[misc]  # ty: ignore[invalid-typed-dict-field]
    checked: NotRequired[Never | N]  # type: ignore[misc]  # ty: ignore[invalid-typed-dict-field]


class ChoiceFieldAttrsOf[T: AttrText](_ChoiceFieldAttrs[T, Never]):
    """Attributes of the component ``ChoiceField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """


class ChoiceFieldAttrs(ChoiceFieldAttrsOf[str]):
    """Attributes of the component ``ChoiceField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """


class ChoiceField(FormField[NoChildren, ChoiceFieldAttrs]):
    """Represents a group of HTML ``input`` elements with an optional label.

    Example:

        ChoiceField(
            choices=[("r", "Red"), ("b", "Blue")],
            selected="b",
            label="Color",
            name="color",
        )

    It makes this HTML:

        <div role="radiogroup" aria-labelledby="color-label" class="form-field">
          <p id="color-label" class="form-label">Color</p>
          <div class="choice-field">
            <input id="color-r" value="r" name="color" type="radio">
            <label for="color-r">Red</label>
          </div>
          <div class="choice-field">
            <input id="color-b" value="b" checked="checked" name="color" type="radio">
            <label for="color-b">Blue</label>
          </div>
        </div>

    The text of a choice can have elements: ``("p", t"{b('Post')}, two days")``. A
    choice that nobody can take is ``Option("Post", value="p", disabled=True)``. With
    ``("p", Item("Post", note="Two days", side="€4.50"))``, it is a row as in a list.

    Other attributes, such as ``required``, go to each ``input``. With
    ``type="checkbox"``, people can choose more of them.

    The label is the name of the group for screen readers. Its ``id`` is the ``id`` or
    the ``name`` of the field with ``-label`` at the end.

    The ``id`` of each input is ``{name}-{value}``. With the ``id`` attribute, the
    whole field gets that ``id`` and the inputs get ``{id}-{value}``.
    """

    styles = style.use(
        lambda theme: {
            ".form-field p.form-label": {
                "margin-block-end": theme.sizes.xxs,
                "font-weight": "bold",
            },
            ".form-field * + *": {
                "margin-block-start": theme.sizes.xxxxs,
            },
            **_get_radio(theme),
            # The whole row of an ``Item`` can be pressed, but links in it still work
            ".choice-field.entry": {"position": "relative", "isolation": "isolate"},
            ".choice-field.entry > label": {"inline-size": "100%"},
            ".choice-field .entry-side": {"margin-block-start": "0"},
            ".choice-field.entry > label::before": {
                "content": '""',
                "position": "absolute",
                "inset": "0",
                "z-index": -1,
            },
        }
    )

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_ChoiceFieldAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = self.attrs_for(input)
        if attrs.get("type") is None:
            attrs["type"] = "radio"
        is_radio = attrs["type"] == "radio"
        role = "radiogroup" if is_radio else "group"
        field_id = attrs.pop("id", None)
        group: dict[str, Any] = {"id": field_id} if field_id else {}

        elements: list[ComplexChildren] = []

        if text := self.attrs.get("label"):
            label_id = field_id or attrs.get("name")
            if label_id:
                label_id = f"{format_attr_value('id', label_id)}-label"
                group |= {"role": role, "aria_labelledby": label_id}
                elements.append(Paragraph(text, id=label_id, classes=["form-label"]))
            else:
                elements.append(Paragraph(text, classes=["form-label"]))

        if error := self._create_error(group, field_id or attrs.get("name")):
            group["role"] = role
            if not is_radio:
                # Only a group of radio buttons can be invalid as a whole
                attrs["aria_invalid"] = group.pop("aria_invalid")

        for key in ("value", "checked"):  # Each choice has its own
            if (own := attrs.pop(key, None)) is not None:
                choice = repr(own) if key == "value" else "'...'"
                raise TypeError(
                    f"{type(self).__name__} got {key}={own!r}, but each choice has its "
                    f"own. Use selected={choice} for the one that is chosen."
                )
        # Another field can have the same values
        prefix = format_attr_value("id", field_id or attrs.get("name"))
        selected = self.attrs.get("selected")
        choices = [*map(_read_option, self.attrs["choices"])]
        rows: Any = [li(x["label"]) for x in choices]
        if any(isinstance(x["label"], Item) for x in choices):
            texts = (x["label"] for x in choices)
            items = [x if isinstance(x, Item) else Item(x) for x in texts]
            rows = [cast(Item, x).render() for x in _get_items(items)]
        for item, row in zip(choices, rows, strict=True):
            value, _ = item.pop("value"), item.pop("label")
            classes = [*_get_list(row.attrs.get("classes")), "choice-field"]
            row_attrs: dict[str, Any] = {**row.attrs, "classes": classes}
            is_default = item.pop("selected", None)
            choice_id = f"{prefix}-{value}" if prefix else value
            elements.append(
                div(
                    input(
                        id=choice_id,
                        value=value,
                        checked=value == selected if selected else is_default,
                        **{**attrs, **item},
                    ),
                    label(*row.children, for_=choice_id),
                    **row_attrs,
                )
            )

        return div(*elements, *error, **group)


class TextAreaField(FormField[PrimitiveChildren, TextAreaFieldAttrs]):
    """Represents the HTML ``textarea`` element with an optional ``label`` element.

    Example:

        TextAreaField("Ring twice.", label="Note", name="note", rows=3)

    It makes this HTML:

        <div class="form-field">
          <label for="note">Note</label>
          <textarea name="note" rows="3" id="note">Ring twice.</textarea>
        </div>

    The text is a child, there is no ``value``. All attributes except ``label`` and
    ``error`` go to the ``textarea``. The ``id`` is the ``name`` if you do not set
    another one.
    """

    _field_name = "textarea"

    def __init__(
        self,
        *children: Nested[PrimitiveChildren | None],
        **attrs: Unpack[_TextAreaFieldAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        return div(*self._create_parts(textarea))


class _RefreshFormAttrs[T: AttrText, N: Literal[None]](_FormAttrs[T, N], total=False):
    refresh: Sequence[str] | N
    """The ids of the elements that change when the form is sent."""


class RefreshFormAttrs(_RefreshFormAttrs[str, Never], total=False):
    pass


# Without this code, for example because of a Content-Security-Policy, htmx replaces the
# whole content of the page. So a person always sees the answer. The HTML of another
# site must not get into the page, so the browser goes there.
_REFRESH = """
if (event.target !== this) return;
const {xhr, etc, pathInfo, requestConfig} = event.detail;
if (new URL(xhr.responseURL, location.href).origin !== location.origin) {
  event.preventDefault();
  return location.assign(xhr.responseURL);
}
if (/^hx-(location|re(direct|fresh|target|swap|select)):/im
  .test(xhr.getAllResponseHeaders())) return;
const page = document.createElement("template");
page.innerHTML = xhr.response;
if (!xhr.response.trim() || page.content.querySelector(ids)) {
  etc.selectOOB = ids;
  etc.swapOverride = "none";
  return;
}
const sent = new URL(pathInfo.finalRequestPath, location.href);
sent.hash = "";
const isOther = requestConfig.verb === "get" || xhr.responseURL !== sent.href;
if (isOther && xhr.status < 300) {
  event.preventDefault();
  location.assign(xhr.responseURL);
}
"""
# The same for htmx 4, which would also replace the page with an error of the server
_REFRESH_4 = """
if (event.target !== this) return;
const {hx, request, response: {raw: {url, status}}, text} = ctx;
if (new URL(url, location.href).origin !== location.origin) {
  event.preventDefault();
  return location.assign(url);
}
if (["location", "redirect", "refresh", "retarget", "reswap", "reselect"]
  .some(name => name in hx)) return;
const page = document.createElement("template");
page.innerHTML = text;
const isThere = page.content.querySelector(ids);
if (isThere || !text.trim() || status >= 400) {
  ctx.selectOOB = isThere && ids;
  ctx.swap = "none";
  return;
}
if (request.method === "GET" || url !== new URL(request.action, location.href).href) {
  event.preventDefault();
  location.assign(url);
}
"""


# In front of the values, htmx 2 writes "&" also after a question mark, as in "/?&q=tea"
_PATH = """
if (event.target === this && event.detail.path === "?")
  event.detail.path = location.origin + location.pathname;
"""


# A choice is finished with the click, so it does not wait and also ends the wait of a
# text before it. ``target:`` needs no eval, as a filter in brackets would, but htmx 2
# and 4 have no common way to write a comma in it.
_TRIGGER = (
    "input delay:300ms, "
    "change target::not(:not(select):not([type=radio]):not([type=checkbox])), submit"
)


def _create_refresh(ids: Sequence[str], method: object, action: object) -> Any:
    """Create attributes for htmx, which takes some elements from the whole page."""
    if isinstance(ids, str):
        raise TypeError(f"Form(refresh=...) needs a list of ids: refresh=[{ids!r}]")
    if not all(ids):
        raise ValueError(f"Form(refresh={ids!r}) has an empty id")
    if any("#" in id for id in ids):
        right = [id.rpartition("#")[2] for id in ids]
        raise ValueError(f"Form(refresh=...) needs ids without '#': refresh={right}")
    # The rules of CSS.escape, but with numbers, because htmx splits the text at ":"
    special = re.compile(r"^\d|(?<=^-)\d|^-$|[^\w-]")
    names = [special.sub(lambda x: f"\\{ord(x[0]):06x}", id) for id in ids]
    selector = json.dumps(",".join(f"#{name}" for name in names))
    attrs = {
        "hx_on__before_on_load": JavaScript(f"const ids = {selector};{_REFRESH}"),
        "hx-on::after:request": JavaScript(f"const ids = {selector};{_REFRESH_4}"),
        "hx_target": "body",
        "hx_swap": "innerHTML show:window:top",
        "hx_sync": "this:replace",  # An older answer must not replace a newer one
    }
    if str(method).lower() == "post":
        # "#" is the current address, an empty attribute would not be written
        return {"hx_post": action or "#", **attrs}
    if not action:
        attrs["hx_on__config_request"] = JavaScript(_PATH)
    return {
        # Without the question mark, htmx would add the values to the current ones
        "hx_get": action or "?",
        "hx_trigger": _TRIGGER,
        "hx_replace_url": "true",
        **attrs,
    }


def _get_filter(theme: Any) -> Any:
    """Get the rules of a form that searches, which must not fill a whole phone."""
    form = ".form:is([method=get], .hero .sidebar *)"
    group = f"{form} > :is(.grid, .switcher)"
    short = f":is({form}, {group}) > .short-field"
    row = shared.get_field_row(form, f":is({form}, {group}) > .form-field")
    return {
        "@media screen and (max-width: 40em)": {
            **row,
            form: {
                **row[form],
                "flex-flow": "row wrap",
                "gap": f"{theme.sizes.xl} {theme.sizes.m}",
            },
            # Its fields are laid out by the form, together with all others
            f"{group}:has(> .form-field)": {"display": "contents"},
            f"{group} > .form-field": {"flex": "none", "inline-size": "100%"},
            f"{form} > *": {"margin-block-start": 0},
            f"{form} > :is(button, .btn)": {"align-self": "auto"},
            # Two in a row, unless a date would not fit
            short: {
                "flex": f"1 1 calc((100% - {theme.sizes.m}) / 2)",
                "inline-size": "auto",
                "min-inline-size": "auto",
            },
            f"{short} > :is(input, select)": {
                "padding-inline-start": theme.sizes.xxs,
                "text-overflow": "ellipsis",
            },
            f"{short} > select": {
                "padding-inline-end": "1.8em",
                # Half a pixel in the width would make a gap in the middle of the arrow
                "background-position": "right 1.1em center, right 0.8em center",
            },
            # Chrome says that a date needs much more
            f"{short}:has(> [type=date])": {"min-inline-size": "8.5em"},
        },
    }


class Form(Component[ComplexChildren, RefreshFormAttrs]):
    """A component helper for creating HTML forms.

    With ``refresh``, htmx sends the form and changes only the elements with these ids.
    The handler returns the whole page as always, so it also works without JavaScript.
    With ``method="get"``, it is sent also while a person types:

        search = field("q", label="Search", type="search")
        results = Table(heads, *rows, id="results", empty="No orders found.")

        Form(search, results, method="get", action="/orders", refresh=["results"])

    An answer without any of the ids is another page, for example after a redirect to
    the one with the thanks or to sign in. The browser goes there as after any form.

    On a phone, short fields of a form with ``method="get"`` or at the ``side`` of a
    ``Hero`` are next to each other: numbers, dates, times and selects.

    A form with mistakes needs its id in ``refresh`` and the status 200, because only
    htmx 4 shows an answer with 422.

    If there is a file input among the children, the form gets the attribute
    ``enctype="multipart/form-data"``, because browsers send no files without it. Set
    ``enctype`` yourself if the input is created only in ``render`` of a component.
    """

    classes = ["form", "stack"]
    styles = style.use(lambda theme: {} if theme.look == "1.6" else _get_filter(theme))

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_RefreshFormAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> form:
        attrs: dict[str, Any] = dict(self.attrs)
        if ids := attrs.pop("refresh", None):
            method, action = attrs.get("method"), attrs.get("action")
            attrs = _create_refresh(ids, method, action) | attrs
        is_missing = attrs.get("enctype") is None
        if is_missing and "enctype" not in (attrs.get("attrs") or ()):
            if _has_file_input(self):
                attrs["enctype"] = "multipart/form-data"
        return form(*self.children, **attrs)


def _has_file_input(element: BaseElement) -> bool:
    """Check if there is a file input in the children, without rendering them."""
    for child in element.children:
        if not isinstance(child, BaseElement):
            continue
        if isinstance(child, input | InputField):
            attrs = {**child.attrs, **(child.attrs.get("attrs") or {})}
            if format_attr_value("type", attrs.get("type")).lower() == "file":
                return True
        elif _has_file_input(child):
            return True
    return False


def _get_texts(value: Any, offered: Iterable[str]) -> dict[str, str]:
    """Get the texts of one value or of a list, to compare them with offered options.

    An option can have the value of an enum or the text that Ludic writes for it, and
    any text that ``Parser`` reads as the ``bool``, so each of them has the value. For
    other types, there is only one text.
    """
    values = value if isinstance(value, list | tuple | set | frozenset) else [value]
    texts: dict[str, str] = {}
    for item in values:
        if item is not None:
            text = str(item.value if isinstance(item, Enum) else item)
            texts |= {text: text, str(item): text}
        if isinstance(item, bool):
            same = TRUE_TEXTS if item else FALSE_TEXTS
            texts |= {x: str(item) for x in offered if x.strip().lower() in same}
    return texts


def _is_list(attrs: Mapping[str, Any]) -> bool:
    """Check if a select shows more options at once, so it can have none selected."""
    return bool(attrs.get("multiple")) or str(attrs.get("size") or 1) != "1"


def _read_option(item: Any) -> dict[str, Any]:
    """Get the attributes of an option in any form, with its text as the ``label``."""
    if isinstance(item, Option | option):
        value, text = item.attrs.get("value"), item.text
        own: Any = item.children if text.strip() else item.attrs.get("label") or ""
        if len(item.children) == 1 and isinstance(item.children[0], Item):
            own = item.children[0]
        return {**item.attrs, "value": text if value is None else value, "label": own}
    if isinstance(item, BaseElement):
        name = type(item).__name__
        raise TypeError(f"{name} is not an option. Only a select can have groups.")
    value, text = item if isinstance(item, tuple | list) else (item, item)
    return {"value": value, "label": text}


def _read_options(options: Any, group: Any = None) -> Iterator[dict[str, Any]]:
    """Get the attributes of all options, also with the name of their group."""
    for item in options.items() if isinstance(options, Mapping) else options:
        attrs = _read_option(item)
        if isinstance(attrs["label"], Mapping | list):
            yield from _read_options(attrs["label"], attrs["value"])
        else:
            yield {**attrs, "group": group}


def _create_options(options: list[Any], value: Any, hint: Any = None) -> list[Any]:
    """Create options and select the ones with the current value, if there are any."""
    # The metadata are used for more fields, so the options must not be changed.
    result: list[dict[str, Any]] = [dict(option) for option in options]
    for item in result:
        own = item.get("value")
        if "label" not in item:
            text = own.value if isinstance(own, Enum) else own
            item["label"] = get_heading(str(text))
        # Values from a database can be numbers, and True would be a boolean attribute
        if own is not None and not isinstance(own, str | Template):
            item["value"] = str(own)
        if own == "" and item["label"] in ("", " "):
            item["label"] = hint or "–"  # Nobody knows the language of the page
    current = _get_texts(value, [str(option.get("value")) for option in result])

    if any(str(option.get("value")) in current for option in result):
        for option in result:
            option["selected"] = str(option.get("value")) in current

    children: list[Any] = []
    for group, items in groupby(result, lambda option: option.pop("group", None)):
        created = [Option(option.pop("label"), **option) for option in items]
        children += [optgroup(*created, label=group)] if group else created
    return children


def _get_value(attrs: Any, name: str) -> Any:
    """Get a value from a mapping or from an attribute of an object."""
    if not isinstance(attrs, Mapping):
        if hasattr(attrs, name) or not hasattr(attrs, "get"):
            return getattr(attrs, name, None)
    return attrs.get(name)


def _is_form(values: Any) -> bool:
    return isinstance(values, Mapping) and hasattr(values, "getlist")


def _read_value(
    values: Any, name: str, field: FieldMeta, declared: Field | None
) -> Any:
    """Get the value of a field from a form, a mapping or an object."""
    if _is_form(values):
        return _get_submitted(values, name, field, declared)
    return _get_value(values, name)


def _format_field(
    name: str, field: FieldMeta, declared: Field | None, value: Any, is_form: bool
) -> BaseElement:
    """Create the field, with what the browser should check by the declared type."""
    element = field.format(name, value)
    if declared is None or not isinstance(element, FormField):
        return element
    if declared.type in (float, Decimal) and (value is None or is_form):
        if isinstance(element, InputField) and field.type in ("number", "range"):
            element.attrs.setdefault("step", "any")
    if declared.must_be_filled and field.type != "hidden":
        element.attrs.setdefault("required", True)
    return element


def _create_messages(errors: Mapping[str, str], keys: Container[str]) -> list[p]:
    """Create the errors without a visible field, which nothing else points to."""
    return [
        # Without the name of the key, nobody would know what the message is about
        p(
            f"{name}: {text}" if name in keys else text,
            role="alert",
            classes=["form-error"],
        )
        for name, text in errors.items()
    ]


def _get_submitted(
    form: Any, name: str, field: FieldMeta, declared: Field | None
) -> Any:
    """Get what a person filled in, so that the field can show it again."""
    if field.type in ("file", "password") and field.kind == "input":
        return None  # Browsers do not fill in a file, and passwords stay secret
    values = [value for value in form.getlist(name) if isinstance(value, str)]
    attrs = dict(field.attrs or {})
    if field.kind == "checkbox":
        # Browsers send nothing for a checkbox that is not ticked
        ticked = str(attrs.get("value", "on"))
        return bool(values) and (values[-1] == ticked or is_true(values[-1]))
    has_more = attrs.get("multiple") or (declared and declared.collection)
    if field.kind == "select" and has_more:
        return values
    return SubmittedText(values[-1]) if values else None


def select_current(
    field: Any, value: Any, is_new: bool = False, is_form: bool = False
) -> None:
    """Make sure that the select shows the value, also if no option has it.

    Otherwise, browsers show and send the first option, although nobody chose it. A
    value that is no longer offered gets its own option, except for one from a request.
    Without a value, an empty option is selected. An option selected in the metadata is
    the default of new forms, not this value.
    """
    children = field.attrs.get("choices") or field.children
    groups = [x.children if isinstance(x, optgroup) else (x,) for x in children]
    options = [x for group in groups for x in group if isinstance(x, Option)]
    if is_new and any(item.attrs.get("selected") for item in options):
        return
    offered = {str(item.attrs.get("value")) for item in options}
    current = _get_texts(value, offered)
    found = {current[text] for text in offered if text in current}
    is_radio = isinstance(field, ChoiceField)
    others = {*current.values()} - found - {""}
    if others and not is_form and not is_radio:
        for item in options:
            item.attrs["selected"] = str(item.attrs.get("value")) in current
        # In the order of the values
        texts = [text for text in dict.fromkeys(current.values()) if text in others]
        field.children = (
            *field.children,
            *(Option(get_heading(x), value=x, selected=True) for x in texts),
        )
        return
    if found:
        return
    is_list = _is_list(field.attrs)
    if is_list and value is None:
        return
    for item in options:
        item.attrs["selected"] = False
    if is_list or is_radio:
        return
    for item in options:
        if item.attrs.get("value") == "":
            item.attrs["selected"] = True
            return
    field.children = (Option("–", value="", selected=True), *field.children)


@overload
def create_fields(
    attrs: Any,
    spec: type[TAttrs],
    *,
    errors: Mapping[str, str] | None = None,
    all_fields: bool | None = None,
) -> tuple[ComplexChildren, ...]: ...


@overload
def create_fields(
    *,
    spec: type[TAttrs],
    errors: Mapping[str, str] | None = None,
    all_fields: bool | None = None,
) -> tuple[ComplexChildren, ...]: ...


def create_fields(
    attrs: Any = None,
    spec: Any = None,
    *,
    errors: Mapping[str, str] | None = None,
    all_fields: bool | None = None,
) -> tuple[ComplexChildren, ...]:
    """Create form fields for the keys with :class:`FieldMeta`.

    Example:

        class CustomerAttrs(Attrs):
            id: str
            name: Annotated[
                str,
                FieldMeta(label="Customer Name"),
            ]

        customer = CustomerAttrs(id=1, name="John Doe")
        fields = create_fields(customer, spec=CustomerAttrs)

        form = Form(*fields)

    Args:
        attrs (Any): Without it, all fields are empty, but options selected in the
            metadata stay. For a mapping or an object, a missing value or None has no
            field, see ``all_fields``. ``FormData`` shows all fields as the person
            filled them in, except passwords and files. A select without a value
            starts with an empty option, and a value that is not offered is added.
        spec (type[TAttrs]): The specification of the attributes.
        errors (Mapping[str, str]): Messages by the names of the fields, for example
            ``ValidationError.errors``. Their fields are always there. Messages with
            another key, such as ``"form"``, are above the first field.
        all_fields (bool): For a mapping or an object, True shows a missing value or
            None as an empty field, and False leaves it out without a warning.

    Returns:
        ComplexChild: list of form fields.
    """
    if spec is None:
        raise TypeError("create_fields() needs the class with the fields as 'spec'")
    is_form = _is_form(attrs)
    show_all = all_fields or attrs is None or is_form
    keys = get_fields(spec)
    fields: list[ComplexChildren] = []
    missing: list[str] = []
    messages = {name: text for name, text in (errors or {}).items() if text}

    for name, metadata in get_spec_metadata(spec, FieldMeta).items():
        value = _read_value(attrs, name, metadata, keys[name])
        if value is None and not show_all and name not in messages:
            missing.append(name)
            continue

        field = _format_field(name, metadata, keys[name], value, is_form)
        if isinstance(field, SelectField | ChoiceField):
            select_current(field, value, is_new=attrs is None, is_form=is_form)
        if isinstance(field, FormField) and metadata.type != "hidden":
            if error := messages.pop(name, None):
                field.attrs["error"] = error
        fields.append(field)

    if missing and all_fields is None:
        warn_caller(
            f"create_fields() made no field for {', '.join(map(repr, missing))} of "
            f"{spec.__name__}, because the value is missing or None. Use "
            "all_fields=True to show it empty, or all_fields=False to leave it out.",
            MissingFieldWarning,
        )
    return (*_create_messages(messages, keys), *fields)


class _OneFieldAttrs(
    _FieldAttrs[AttrText, None], _UntypedInputAttrs[AttrText, None], total=False
):
    """Attributes of all elements that :class:`Fields` creates."""

    type: InputType | Literal["select", "textarea"] | None
    cols: int | None
    rows: int | None
    wrap: Literal["hard", "soft"] | None


OneField: TypeAlias = InputField | SelectField | TextAreaField | ChoiceField


class Fields:
    """Creates the fields of a form one by one, each with its value and its error.

    Example:

        field = Fields(request.query_params, errors)

        Form(
            field("first_name"),  # The label is "First name"
            field("email", label="E-mail", type="email", autocomplete="email"),
            field("size", options=["S", "M", "L"]),
            field("country", options={"cz": "Czechia", "sk": "Slovakia"}),
            field("delivery", type="radio", options={"post": t"{b('Post')}, 2 days"}),
            field("note", type="textarea", rows=4),
            field("consent", type="checkbox", label="I agree"),
        )

    All other attributes go to the element, as in :class:`InputField`. ``value`` or
    ``checked`` is only the default, for a name that is not among the values. A hidden
    field keeps the ``value`` of the call, so that no link can change it, and ``None``
    leaves it empty.

    Args:
        values: A mapping, an object or ``FormData``, as for :func:`create_fields`. A
            password and a file never come back to the page.
        errors: Messages by the names of the fields. One for the whole form, such as
            ``errors.get("form")``, has no field, so show it yourself.
        spec: The class of the ``Parser``. A field is ``required`` if its text has
            ``not_empty`` there, and :class:`FieldMeta` says the label, the type, the
            options and the rest. What a call says wins over it.
    """

    def __init__(
        self,
        values: object = None,
        errors: Mapping[str, str] | None = None,
        *,
        spec: type[TAttrs] | None = None,
    ) -> None:
        self.values = values
        self.errors = errors or {}
        cls: Any = spec
        self._types = get_fields(cls) if cls else {}
        self._metadata: Mapping[str, FieldMeta] = (
            get_spec_metadata(cls, FieldMeta) if cls else {}
        )

    def __call__(
        self,
        name: str,
        /,
        *,
        options: _Options | None = None,
        **attrs: Unpack[_OneFieldAttrs],
    ) -> OneField:
        """Create the field with the name.

        With ``options``, it is a select, or radio buttons if the ``type`` is "radio".
        See :class:`FieldMeta` for their forms.
        """
        own = self._metadata.get(name) or FieldMeta()
        given: Any = {**(own.attrs or {}), **attrs}
        kind, type_ = own.kind, given.pop("type", None)
        if type_:
            _check_word(f"The field {name!r}", "type", type_, _FIELD_TYPES)
            kind = "input"
        if options is None and type_ in (None, "select", "radio"):
            options = own.options
        elif options is None:  # Another type than a select in the metadata
            given.pop("options", None)
        label = given.pop("label", None if type_ == "hidden" else own.label)
        error = given.pop("error", None) or self.errors.get(name)
        changes = {"type": type_ or own.type, "label": label, "options": options}
        meta = replace(own, kind=kind, attrs=given, **changes)
        if label == "auto":
            meta.label = get_text(name)
        elif not label and meta._needs_aria_label(given):
            text = get_text(name.partition(":")[0])
            given["aria_label"] = given.get("placeholder") or text
        key = "checked" if meta.kind == "checkbox" else "value"
        is_alone = meta.kind == "input" and meta.type == "radio"  # With its own value
        default = None if is_alone else cast(Any, meta.attrs).pop(key, None)
        is_fixed = meta.type == "hidden" and "value" in attrs
        field = self._create(name, meta, default, is_fixed)
        cast(dict[str, Any], field.attrs)["error"] = error
        check_passed_on(field, attrs)
        return field

    def _create(
        self, name: str, meta: FieldMeta, default: Any, is_fixed: bool
    ) -> OneField:
        declared = self._types.get(name)
        value = _read_value(self.values, name, meta, declared)
        if is_fixed or meta.kind == "input" and meta.type in ("file", "password"):
            value = None  # Also from a mapping, which can have what a person sent
        value = default if value is None else value
        is_form = _is_form(self.values)
        field = _format_field(name, meta, declared, value, is_form)
        # An empty value of a record must not look like the first option. A new form or
        # an address without the parameter has no value at all, so it starts with it.
        if isinstance(field, SelectField | ChoiceField):
            if value is not None or _has_value(self.values, name):
                select_current(field, value, is_form=is_form)
        return cast(OneField, field)


def _has_value(values: Any, name: str) -> bool:
    return name in values if isinstance(values, Mapping) else hasattr(values, name)
