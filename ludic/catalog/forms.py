"""An experimental module for creating HTML forms."""

from collections.abc import Callable, Container, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from enum import Enum
from string.templatelib import Template
from typing import (
    Any,
    ClassVar,
    Literal,
    Never,
    NotRequired,
    Unpack,
    get_origin,
    overload,
    override,
)

from ludic.annotations import FALSE_TEXTS, TRUE_TEXTS, get_fields, is_true
from ludic.attrs import (
    Attrs,
    AttrText,
    FormAttrs,
    InputAttrs,
    OptionAttrs,
    SelectAttrs,
    TextAreaAttrs,
    _FormAttrs,
    _InputAttrs,
    _OptionAttrs,
    _SelectAttrs,
    _TextAreaAttrs,
)
from ludic.base import BaseElement
from ludic.catalog.typography import Paragraph
from ludic.checks import MissingFieldWarning, SubmittedText, warn_caller
from ludic.components import Component
from ludic.format import format_attr_value
from ludic.html import div, form, input, label, option, p, select, style, textarea
from ludic.types import (
    AnyChildren,
    ComplexChildren,
    Nested,
    NoChildren,
    PrimitiveChildren,
    TAttrs,
    TChildren,
)
from ludic.utils import get_spec_metadata

from .utils import attr_to_camel

DEFAULT_FIELD_PARSERS: Mapping[str, Callable[[Any], PrimitiveChildren]] = {
    "checkbox": lambda value: True if value == "on" else False,
}


class SelectMetaAttrs(SelectAttrs):
    options: list[OptionAttrs]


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
    made from the name of the attribute. Set another one in ``attrs``, or hide a field
    that is only decorative with ``attrs={"aria_hidden": "true"}``.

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

    ``error_message`` is the text for the person if the value is missing or wrong, for
    example in another language. The message of a ``ValidationError`` from ``parser``
    wins over it.
    """

    _is_ludic_field: ClassVar = True  # See ``ludic.annotations.get_form_meta``

    label: str | Literal["auto"] | None = "auto"
    kind: Literal["input", "textarea", "checkbox", "select"] = "input"
    type: Literal[
        "color",
        "date",
        "datetime-local",
        "email",
        "file",
        "hidden",
        "month",
        "number",
        "password",
        "range",
        "search",
        "tel",
        "text",
        "time",
        "url",
        "week",
    ] = "text"
    attrs: InputAttrs | TextAreaAttrs | SelectMetaAttrs | None = None
    parser: Callable[[Any], Any] | None = None
    error_message: str | None = None

    def format(self, key: str, value: Any) -> BaseElement:
        attrs: dict[str, Any] = {} if self.attrs is None else dict(self.attrs)
        attrs["name"] = key

        if self.label == "auto":
            attrs["label"] = attr_to_camel(key)
        elif self.label:
            attrs["label"] = self.label
        elif self._needs_aria_label(attrs):
            # The names of the fields in rows look like "active:id:1"
            attrs["aria_label"] = attr_to_camel(key.partition(":")[0])

        match self.kind:
            case "input" if self.type == "file":
                return InputField(type="file", **attrs)
            case "input":
                if self.type in ("number", "range") and isinstance(
                    value, float | Decimal
                ):
                    attrs.setdefault("step", "any")
                text = self._format_input_value(value)
                return InputField(value=text, type=self.type, **attrs)
            case "checkbox":
                return InputField(checked=bool(value), type="checkbox", **attrs)
            case "select":
                options = _create_options(attrs.pop("options", []), value)
                return SelectField(*options, **attrs)
            case "textarea":
                # The text of a textarea is its child, there is no "value" attribute.
                return TextAreaField(*(() if value is None else (value,)), **attrs)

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
        if "hidden" in (self.type, attrs.get("type")):
            return False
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


class FormField(Component[TChildren, TAttrs]):
    """Base class for form fields."""

    classes = ["form-field"]
    styles = style.use(
        lambda theme: {
            ".form-field label": {
                "display": "block",
                "font-weight": "bold",
                "margin-block-end": theme.sizes.xxs,
            },
            # The text of the inputs is smaller, so their own limit would be narrower
            # than the one of a button in the same form.
            ".form-field": {
                "max-inline-size": theme.measure,
            },
            (".form-field input", ".form-field textarea", ".form-field select"): {
                "inline-size": "100%",
                "max-inline-size": "none",
                "padding": f"{theme.sizes.xxxxs} {theme.sizes.xs}",
                "border": (
                    f"{theme.borders.thin} solid {theme.colors.light.darken(2)}"
                ),
                "border-radius": theme.rounding.normal,
                "box-sizing": "border-box",
                "font-size": theme.fonts.size * 0.9,
                "transition": "all 0.3s ease-in-out",
                "resize": "vertical",
                "background-color": theme.colors.white,
            },
            # The placeholders of browsers are gray, which is not readable on dark.
            **(
                {
                    ".form-field ::placeholder": {
                        "color": (
                            f"color-mix(in srgb, {theme.colors.dark} 80%, "
                            f"{theme.colors.white})"
                        ),
                        "opacity": "1",
                    }
                }
                if theme.color_scheme == "dark"
                else {}
            ),
            (".form-field input", ".form-field select"): {
                "height": theme.sizes.xxxxl,
            },
            ".form-field input[type=checkbox]": {
                "height": theme.sizes.m,
                "width": theme.sizes.m,
            },
            # The own color of danger is not readable on every background
            ".form-error": {
                "color": (
                    f"color-mix(in srgb, {theme.colors.danger} 60%, "
                    f"{theme.colors.black})"
                ),
                "margin-block": f"{theme.sizes.xxs} 0",
            },
            ".box.invert .form-error": {
                "color": "inherit",
            },
            (
                ".form-field input[aria-invalid=true]",
                ".form-field textarea[aria-invalid=true]",
                ".form-field select[aria-invalid=true]",
            ): {
                "border-color": theme.colors.danger,
            },
            # Checkboxes and radio buttons have no border, so it is not enough
            (
                ".form-field input:focus-visible",
                ".form-field textarea:focus-visible",
                ".form-field select:focus-visible",
            ): {
                "outline": f"{theme.borders.thin} solid {theme.colors.dark}",
                "border-color": theme.colors.dark,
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
        if for_:
            return label(text, for_=for_)
        else:
            return label(text)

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
    """

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_InputFieldAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = self._attrs_with_id(input)

        elements: list[ComplexChildren] = []
        if text := self.attrs.get("label"):
            elements.append(self.create_label(text=text, for_=attrs.get("id", "")))
        error = self._create_error(attrs, attrs.get("id"))
        elements.append(input(**attrs))

        return div(*elements, *error)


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


class SelectField(FormField[Option, SelectFieldAttrs]):
    """Represents the HTML ``select`` element with an optional ``label`` element.

    Example:

        SelectField(
            Option("Red", value="r"),
            Option("Blue", value="b", selected=True),
            label="Color",
            name="color",
        )

    It makes this HTML:

        <div class="form-field">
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
        *children: Nested[Option | None],
        **attrs: Unpack[_SelectFieldAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = self._attrs_with_id(select)

        elements: list[ComplexChildren] = []
        if text := self.attrs.get("label"):
            elements.append(self.create_label(text=text, for_=attrs.get("id", "")))
        error = self._create_error(attrs, attrs.get("id"))
        elements.append(select(*self.children, **attrs))

        return div(*elements, *error)


class _ChoiceFieldAttrs[T: AttrText, N: Literal[None]](
    _FieldAttrs[T, N], _InputAttrs[T, N]
):
    """Attributes of the component ``InputField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """

    choices: list[tuple[str, str]]
    selected: NotRequired[str | N]
    # Each choice has its own. ``selected`` says which one is chosen.
    value: NotRequired[Never | N]  # type: ignore[misc]  # ty: ignore[invalid-typed-dict-field]
    checked: NotRequired[Never | N]  # type: ignore[misc]  # ty: ignore[invalid-typed-dict-field]


class ChoiceFieldAttrsOf[T: AttrText](_ChoiceFieldAttrs[T, Never]):
    """Attributes of the component ``InputField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """


class ChoiceFieldAttrs(ChoiceFieldAttrsOf[str]):
    """Attributes of the component ``InputField``.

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
            <input id="r" value="r" name="color" type="radio">
            <label for="r">Red</label>
          </div>
          <div class="choice-field">
            <input id="b" value="b" checked="checked" name="color" type="radio">
            <label for="b">Blue</label>
          </div>
        </div>

    Other attributes, such as ``required``, go to each ``input``. With
    ``type="checkbox"``, people can choose more of them.

    The label is the name of the group for screen readers. Its ``id`` is the ``id`` or
    the ``name`` of the field with ``-label`` at the end.

    The ``id`` of each input is the value of its choice. With the ``id`` attribute,
    the whole field gets that ``id`` and the inputs get ``{id}-{value}``.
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
            ".form-field input[type=radio]": {
                "inline-size": "auto",
                "vertical-align": "middle",
                "height": theme.sizes.m,
                "margin-inline": theme.sizes.m,
            },
            ".form-field input[type=radio] + label": {
                "display": "inline-block",
                # The rest of the line is the input with its margins
                "max-inline-size": f"calc(100% - 4 * {theme.sizes.m})",
                "min-height": theme.sizes.m,
                "vertical-align": "top",
                "font-weight": "normal",
                "margin-block": "0",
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
        for value, text in self.attrs["choices"]:
            choice_id = (
                f"{format_attr_value('id', field_id)}-{value}" if field_id else value
            )
            elements.append(
                div(
                    input(
                        id=choice_id,
                        value=value,
                        checked=bool(value and value == self.attrs.get("selected")),
                        **attrs,
                    ),
                    label(text, for_=choice_id),
                    classes=["choice-field"],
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
        attrs = self._attrs_with_id(textarea)

        elements: list[ComplexChildren] = []
        if text := self.attrs.get("label"):
            elements.append(self.create_label(text=text, for_=attrs.get("id", "")))
        error = self._create_error(attrs, attrs.get("id"))
        elements.append(textarea(*self.children, **attrs))

        return div(*elements, *error)


class Form(Component[ComplexChildren, FormAttrs]):
    """A component helper for creating HTML forms.

    If there is a file input among the children, the form gets the attribute
    ``enctype="multipart/form-data"``, because browsers send no files without it. Set
    ``enctype`` yourself if the input is created only in ``render`` of a component.
    """

    classes = ["form", "stack"]

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_FormAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> form:
        attrs: dict[str, Any] = dict(self.attrs)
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


def _create_options(options: list[OptionAttrs], value: Any) -> list[Option]:
    """Create options and select the ones with the current value, if there are any."""
    # The metadata are used for more fields, so the options must not be changed.
    result: list[dict[str, Any]] = [dict(option) for option in options]
    for item in result:
        own = item.get("value")
        if "label" not in item:
            text = own.value if isinstance(own, Enum) else own
            item["label"] = attr_to_camel(str(text))
        # Values from a database can be numbers, and True would be a boolean attribute
        if own is not None and not isinstance(own, str | Template):
            item["value"] = str(own)
    current = _get_texts(value, [str(option.get("value")) for option in result])

    if any(str(option.get("value")) in current for option in result):
        for option in result:
            option["selected"] = str(option.get("value")) in current

    return [Option(option.pop("label"), **option) for option in result]


def _get_value(attrs: Any, name: str) -> Any:
    """Get a value from a mapping or from an attribute of an object."""
    if not isinstance(attrs, Mapping):
        if hasattr(attrs, name) or not hasattr(attrs, "get"):
            return getattr(attrs, name, None)
    return attrs.get(name)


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


def _get_submitted(form: Any, name: str, field: FieldMeta, type_: Any) -> Any:
    """Get what a person filled in, so that the field can show it again."""
    if field.type in ("file", "password") and field.kind == "input":
        return None  # Browsers do not fill in a file, and passwords stay secret
    values = [value for value in form.getlist(name) if isinstance(value, str)]
    attrs = dict(field.attrs or {})
    if field.kind == "checkbox":
        # Browsers send nothing for a checkbox that is not ticked
        ticked = str(attrs.get("value", "on"))
        return bool(values) and (values[-1] == ticked or is_true(values[-1]))
    if field.kind == "select" and (get_origin(type_) is list or attrs.get("multiple")):
        return values
    return SubmittedText(values[-1]) if values else None


def select_current(
    field: SelectField, value: Any, is_new: bool = False, is_form: bool = False
) -> None:
    """Make sure that the select shows the value, also if no option has it.

    Otherwise, browsers show and send the first option, although nobody chose it. A
    value that is no longer offered gets its own option, except for one from a request.
    Without a value, an empty option is selected. An option selected in the metadata is
    the default of new forms, not this value.
    """
    options = [child for child in field.children if isinstance(child, Option)]
    if is_new and any(item.attrs.get("selected") for item in options):
        return
    offered = {str(item.attrs.get("value")) for item in options}
    current = _get_texts(value, offered)
    found = {current[text] for text in offered if text in current}
    if not is_form and (others := {*current.values()} - found - {""}):
        for item in options:
            item.attrs["selected"] = str(item.attrs.get("value")) in current
        # In the order of the values
        texts = [text for text in dict.fromkeys(current.values()) if text in others]
        field.children = (
            *field.children,
            *(Option(attr_to_camel(x), value=x, selected=True) for x in texts),
        )
        return
    if found:
        return
    is_list = field.attrs.get("multiple") or str(field.attrs.get("size") or 1) != "1"
    if is_list and value is None:
        return
    for item in options:
        item.attrs["selected"] = False
    if is_list:
        return
    for item in options:
        if item.attrs.get("value") == "":
            item.attrs["selected"] = True
            return
    # Without a text, the option needs a label to be valid HTML
    field.children = (Option(value="", label=" ", selected=True), *field.children)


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
    is_form = isinstance(attrs, Mapping) and hasattr(attrs, "getlist")
    show_all = all_fields or attrs is None or is_form
    keys = get_fields(spec)
    fields: list[ComplexChildren] = []
    missing: list[str] = []
    messages = {name: text for name, text in (errors or {}).items() if text}

    for name, metadata in get_spec_metadata(spec, FieldMeta).items():
        type_ = keys[name].type
        value = (
            _get_submitted(attrs, name, metadata, type_)
            if is_form
            else _get_value(attrs, name)
        )
        if value is None and not show_all and name not in messages:
            missing.append(name)
            continue

        field = metadata.format(name, value)
        if isinstance(field, SelectField):
            select_current(field, value, is_new=attrs is None, is_form=is_form)
        elif type_ in (float, Decimal) and (value is None or is_form):
            if isinstance(field, InputField) and metadata.type in ("number", "range"):
                field.attrs.setdefault("step", "any")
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
