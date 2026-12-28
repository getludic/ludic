"""An experimental module for creating HTML forms."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from typing import Any, Literal, NotRequired, Unpack, override

from ludic.attrs import (
    Attrs,
    AttrText,
    FormAttrs,
    FormAttrsOf,
    InputAttrs,
    InputAttrsOf,
    OptionAttrs,
    OptionAttrsOf,
    SelectAttrs,
    SelectAttrsOf,
    TextAreaAttrs,
    TextAreaAttrsOf,
)
from ludic.base import BaseElement
from ludic.catalog.typography import Paragraph
from ludic.components import Component
from ludic.format import format_attr_value
from ludic.html import div, form, input, label, option, select, style, textarea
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

    With ``label=None``, the field has no visible label, for example in a table. Screen
    readers then get its name from ``aria_label``, which is made from the name of the
    attribute. Set another one in ``attrs``, or hide a field that is only decorative
    with ``attrs={"aria_hidden": "true"}``.

    Browsers show an empty field for a value that does not fit to the ``type``, and
    saving the form then deletes the value:

    - ``datetime-local`` and ``time`` have no time zone, so convert the value to the
      zone of the user and remove it with ``replace(tzinfo=None)``.
    - ``month`` and ``week`` need a text such as ``2026-01`` and ``2026-W01``.

    An empty ``range`` or ``color`` still sends a value. A ``range`` is from 0 to 100,
    set ``min`` and ``max`` in ``attrs``. A ``number`` accepts only whole steps from its
    value. A ``float`` or a ``Decimal`` has the step ``any``, but an empty field for
    prices needs ``attrs={"step": "any"}``.
    """

    label: str | Literal["auto"] | None = "auto"
    kind: Literal["input", "textarea", "checkbox", "select"] = "input"
    type: Literal[
        "color",
        "date",
        "datetime-local",
        "email",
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
    parser: Callable[[Any], PrimitiveChildren] | None = None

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

    def parse(self, value: Any) -> PrimitiveChildren:
        if self.parser:
            return self.parser(value)
        elif self.kind == "checkbox" and self.attrs:
            # A ticked checkbox submits its own value, if it has one, instead of "on".
            return value in ("on", dict(self.attrs).get("value"))
        else:
            return DEFAULT_FIELD_PARSERS.get(self.kind, str)(value)

    def __call__(self, value: Any) -> PrimitiveChildren:
        return self.parse(value)


class FieldAttrsOf[T: AttrText](Attrs, total=False):
    """Shared attributes between custom form fields."""

    label: T


class FieldAttrs(FieldAttrsOf[str], total=False):
    """Shared attributes between custom form fields."""


class InputFieldAttrsOf[T: AttrText](FieldAttrsOf[T], InputAttrsOf[T]):
    """Attributes of the component ``InputField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """


class InputFieldAttrs(InputFieldAttrsOf[str]):
    """Attributes of the component ``InputField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """


class SelectFieldAttrsOf[T: AttrText](FieldAttrsOf[T], SelectAttrsOf[T]):
    """Attributes of the component ``SelectField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`SelectAttrs`.
    """


class SelectFieldAttrs(SelectFieldAttrsOf[str]):
    """Attributes of the component ``SelectField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`SelectAttrs`.
    """


class TextAreaFieldAttrsOf[T: AttrText](FieldAttrsOf[T], TextAreaAttrsOf[T]):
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


class InputField(FormField[NoChildren, InputFieldAttrs]):
    """Represents the HTML ``input`` element with an optional ``label`` element.

    Example:

        InputField(label="Name", name="name", required=True)

    It makes this HTML:

        <div class="form-field">
          <label for="name">Name</label>
          <input name="name" required="required" id="name">
        </div>

    All attributes except ``label`` go to the ``input``, also ``class_``, ``type`` and
    ``hx_get``. The ``id`` is the ``name`` if you do not set another one.
    """

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[InputFieldAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = self._attrs_with_id(input)

        elements: list[ComplexChildren] = []
        if text := self.attrs.get("label"):
            elements.append(self.create_label(text=text, for_=attrs.get("id", "")))
        elements.append(input(**attrs))

        return div(*elements)


class Option(Component[AnyChildren, OptionAttrs]):
    """Represents the HTML ``option`` element."""

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[OptionAttrsOf[AttrText]]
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

    All attributes except ``label`` go to the ``select``. The ``id`` is the ``name`` if
    you do not set another one.
    """

    def __init__(
        self, *children: Nested[Option], **attrs: Unpack[SelectFieldAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = self._attrs_with_id(select)

        elements: list[ComplexChildren] = []
        if text := self.attrs.get("label"):
            elements.append(self.create_label(text=text, for_=attrs.get("id", "")))
        elements.append(select(*self.children, **attrs))

        return div(*elements)


class ChoiceFieldAttrsOf[T: AttrText](FieldAttrsOf[T], InputAttrsOf[T]):
    """Attributes of the component ``InputField``.

    The attributes are subclassed from :class:`FieldAttrs` and :class:`InputAttrs`.
    """

    choices: list[tuple[str, str]]
    selected: NotRequired[str]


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

        <div role="group" aria-labelledby="color-label" class="form-field">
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
                "height": theme.sizes.m,
                "font-weight": "normal",
                "margin-block": "0",
            },
        }
    )

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[ChoiceFieldAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = self.attrs_for(input)
        attrs.setdefault("type", "radio")
        field_id = attrs.pop("id", None)
        group: dict[str, Any] = {"id": field_id} if field_id else {}

        elements: list[ComplexChildren] = []

        if text := self.attrs.get("label"):
            label_id = field_id or attrs.get("name")
            if label_id:
                label_id = f"{format_attr_value('id', label_id)}-label"
                group |= {"role": "group", "aria_labelledby": label_id}
                elements.append(Paragraph(text, id=label_id, classes=["form-label"]))
            else:
                elements.append(Paragraph(text, classes=["form-label"]))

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

        return div(*elements, **group)


class TextAreaField(FormField[PrimitiveChildren, TextAreaFieldAttrs]):
    """Represents the HTML ``textarea`` element with an optional ``label`` element.

    Example:

        TextAreaField("Ring twice.", label="Note", name="note", rows=3)

    It makes this HTML:

        <div class="form-field">
          <label for="note">Note</label>
          <textarea name="note" rows="3" id="note">Ring twice.</textarea>
        </div>

    The text is a child, there is no ``value``. All attributes except ``label`` go to
    the ``textarea``. The ``id`` is the ``name`` if you do not set another one.
    """

    def __init__(
        self,
        *children: Nested[PrimitiveChildren],
        **attrs: Unpack[TextAreaFieldAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = self._attrs_with_id(textarea)

        elements: list[ComplexChildren] = []
        if text := self.attrs.get("label"):
            elements.append(self.create_label(text=text, for_=attrs.get("id", "")))
        elements.append(textarea(*self.children, **attrs))

        return div(*elements)


class Form(Component[ComplexChildren, FormAttrs]):
    """A component helper for creating HTML forms."""

    classes = ["form", "stack"]

    def __init__(
        self, *children: Nested[ComplexChildren], **attrs: Unpack[FormAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> form:
        return form(*self.children, **self.attrs)


def _create_options(options: list[OptionAttrs], value: Any) -> list[Option]:
    """Create options and select the ones with the current value, if there are any."""
    # The metadata are used for more fields, so the options must not be changed.
    result: list[dict[str, Any]] = [dict(option) for option in options]
    values = value if isinstance(value, list | tuple | set | frozenset) else [value]
    current = {str(item) for item in values if item is not None}

    if any(str(option.get("value")) in current for option in result):
        for option in result:
            option["selected"] = str(option.get("value")) in current

    return [
        Option(option.pop("label", attr_to_camel(option["value"])), **option)
        for option in result
    ]


def _get_value(attrs: Any, name: str) -> Any:
    """Get a value from a mapping or from an attribute of an object."""
    if not isinstance(attrs, Mapping):
        if hasattr(attrs, name) or not hasattr(attrs, "get"):
            return getattr(attrs, name, None)
    return attrs.get(name)


def create_fields(attrs: Any, spec: type[TAttrs]) -> tuple[ComplexChildren, ...]:
    """Create form fields from the given attributes.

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
        attrs (Any): The mapping or object to create form fields from. Values which
            are missing or None have no field, all others do, even when empty.
        spec (type[TAttrs]): The specification of the attributes.

    Returns:
        ComplexChild: list of form fields.
    """
    fields: list[ComplexChildren] = []

    metadata_list = get_spec_metadata(spec, FieldMeta)  # type: ignore[arg-type]
    for name, metadata in metadata_list.items():
        value = _get_value(attrs, name)
        if value is not None:
            fields.append(metadata.format(name, value))

    return tuple(fields)
