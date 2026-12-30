import re
import warnings
from collections.abc import Callable, Iterator, Mapping
from string.templatelib import Template
from typing import Any, Final, Generic, Self, Unpack

from .attrs import (
    AreaAttrs,
    AttrText,
    AudioAttrs,
    BaseAttrs,
    BlockquoteAttrs,
    ButtonAttrs,
    CanvasAttrs,
    ColAttrs,
    DataAttrs,
    DelAttrs,
    DetailsAttrs,
    DialogAttrs,
    EmbedAttrs,
    FieldsetAttrs,
    FormAttrs,
    GlobalAttrs,
    HeadLinkAttrs,
    HtmlAttrs,
    HtmlTagAttrs,
    HyperlinkAttrs,
    IframeAttrs,
    ImgAttrs,
    InputAttrs,
    InsAttrs,
    LabelAttrs,
    LiAttrs,
    MapAttrs,
    MetaAttrs,
    MeterAttrs,
    NoAttrs,
    ObjectAttrs,
    OlAttrs,
    OptgroupAttrs,
    OptionAttrs,
    OutputAttrs,
    ParamAttrs,
    ProgressAttrs,
    QAttrs,
    ScriptAttrs,
    SelectAttrs,
    SlotAttrs,
    SourceAttrs,
    StyleAttrs,
    TdAttrs,
    TextAreaAttrs,
    ThAttrs,
    TimeAttrs,
    TrackAttrs,
    VideoAttrs,
    _AreaAttrs,
    _AudioAttrs,
    _BaseAttrs,
    _BlockquoteAttrs,
    _ButtonAttrs,
    _CanvasAttrs,
    _ColAttrs,
    _DataAttrs,
    _DelAttrs,
    _DetailsAttrs,
    _DialogAttrs,
    _EmbedAttrs,
    _FieldsetAttrs,
    _FormAttrs,
    _GlobalAttrs,
    _HeadLinkAttrs,
    _HtmlAttrs,
    _HtmlTagAttrs,
    _HyperlinkAttrs,
    _IframeAttrs,
    _ImgAttrs,
    _InputAttrs,
    _InsAttrs,
    _LabelAttrs,
    _LiAttrs,
    _MapAttrs,
    _MetaAttrs,
    _MeterAttrs,
    _ObjectAttrs,
    _OlAttrs,
    _OptgroupAttrs,
    _OptionAttrs,
    _OutputAttrs,
    _ParamAttrs,
    _ProgressAttrs,
    _QAttrs,
    _ScriptAttrs,
    _SelectAttrs,
    _SlotAttrs,
    _SourceAttrs,
    _StyleAttrs,
    _TdAttrs,
    _TextAreaAttrs,
    _ThAttrs,
    _TimeAttrs,
    _TrackAttrs,
    _VideoAttrs,
)
from .base import BaseElement
from .contexts import JSFormatter, format_css
from .elements import Element, ElementStrict
from .format import (
    RenderedHTML,
    escape_css,
    format_element,
    get_attr_text,
    is_expanded,
)
from .styles import (
    format_styles,
    from_components,
    from_loaded,
)
from .styles.collect import CachedStyles
from .styles.themes import get_context_theme
from .styles.types import TTheme
from .svg import circle as circle
from .svg import line as line
from .svg import path as path
from .svg import polyline as polyline
from .svg import svg as svg
from .types import (
    AnyChildren,
    ComplexChildren,
    CSSProperties,
    GlobalStyles,
    JavaScript,
    Nested,
    NoChildren,
    PrimitiveChildren,
)


# Most elements take the same, so they inherit the ``__init__`` that checkers read.
class _AnyElement(Element[AnyChildren, GlobalAttrs]):
    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class _ComplexElement(Element[ComplexChildren, GlobalAttrs]):
    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class _EmptyElement(Element[NoChildren, GlobalAttrs]):
    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_GlobalAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class div(_AnyElement):
    html_name = "div"


class span(_AnyElement):
    html_name = "span"


class main(_AnyElement):
    html_name = "main"


class p(_AnyElement):
    html_name = "p"


class a(Element[AnyChildren, HyperlinkAttrs]):
    html_name = "a"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_HyperlinkAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class br(_EmptyElement):
    void_element = True
    html_name = "br"


class button(Element[AnyChildren, ButtonAttrs]):
    html_name = "button"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ButtonAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class label(Element[AnyChildren, LabelAttrs]):
    html_name = "label"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_LabelAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class td(Element[AnyChildren, TdAttrs]):
    html_name = "td"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_TdAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class th(Element[AnyChildren, ThAttrs]):
    html_name = "th"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ThAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class tr(_ComplexElement):
    html_name = "tr"


class thead(_ComplexElement):
    html_name = "thead"


class tbody(_ComplexElement):
    html_name = "tbody"


class tfoot(_ComplexElement):
    html_name = "tfoot"


class table(_ComplexElement):
    html_name = "table"


class li(Element[AnyChildren, LiAttrs]):
    html_name = "li"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_LiAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class ul(_ComplexElement):
    html_name = "ul"


class ol(Element[ComplexChildren, OlAttrs]):
    html_name = "ol"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_OlAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class dt(_AnyElement):
    html_name = "dt"


class dd(_AnyElement):
    html_name = "dd"


class dl(_ComplexElement):
    html_name = "dl"


class section(_AnyElement):
    html_name = "section"


class input(Element[NoChildren, InputAttrs]):
    void_element = True
    html_name = "input"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_InputAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class output(Element[AnyChildren, OutputAttrs]):
    html_name = "output"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_OutputAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class legend(_AnyElement):
    html_name = "legend"


class option(Element[AnyChildren, OptionAttrs]):
    html_name = "option"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_OptionAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class selectedcontent(_EmptyElement):
    """A copy of the selected option, filled in by the browser.

    It belongs into the ``button`` which is the first child of a ``select``.
    """

    html_name = "selectedcontent"


class optgroup(Element[AnyChildren, OptgroupAttrs]):
    html_name = "optgroup"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_OptgroupAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class select(Element[AnyChildren, SelectAttrs]):
    html_name = "select"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_SelectAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class textarea(Element[PrimitiveChildren | Template, TextAreaAttrs]):
    """A multi-line text field.

    A t-string may contain only text. Types cannot check that, and browsers show
    the tags of an element inside of it as text.
    """

    html_name = "textarea"

    def __init__(
        self,
        *children: Nested[PrimitiveChildren | Template | None],
        **attrs: Unpack[_TextAreaAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class fieldset(Element[AnyChildren, FieldsetAttrs]):
    html_name = "fieldset"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_FieldsetAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class form(Element[AnyChildren, FormAttrs]):
    html_name = "form"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_FormAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class img(Element[NoChildren, ImgAttrs]):
    void_element = True
    html_name = "img"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_ImgAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class b(_AnyElement):
    html_name = "b"


class i(_AnyElement):
    html_name = "i"


class s(_AnyElement):
    html_name = "s"


class u(_AnyElement):
    html_name = "u"


class strong(_AnyElement):
    html_name = "strong"


class em(_AnyElement):
    html_name = "em"


class mark(_AnyElement):
    html_name = "mark"


class del_(Element[AnyChildren, DelAttrs]):
    html_name = "del"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_DelAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class ins(Element[AnyChildren, InsAttrs]):
    html_name = "ins"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_InsAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class header(_AnyElement):
    html_name = "header"


class big(_AnyElement):
    html_name = "big"


class small(_AnyElement):
    html_name = "small"


class code(_AnyElement):
    html_name = "code"


class pre(_AnyElement):
    html_name = "pre"


class cite(_AnyElement):
    html_name = "cite"


class blockquote(Element[AnyChildren, BlockquoteAttrs]):
    html_name = "blockquote"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_BlockquoteAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class abbr(_AnyElement):
    html_name = "abbr"


class h1(_AnyElement):
    html_name = "h1"


class h2(_AnyElement):
    html_name = "h2"


class h3(_AnyElement):
    html_name = "h3"


class h4(_AnyElement):
    html_name = "h4"


class h5(_AnyElement):
    html_name = "h5"


class h6(_AnyElement):
    html_name = "h6"


class title(Element[PrimitiveChildren | Template, NoAttrs]):
    """The title of the document.

    A t-string may contain only text. Types cannot check that, and browsers show
    the tags of an element inside of it as text.
    """

    html_name = "title"

    def __init__(
        self,
        *children: Nested[PrimitiveChildren | Template | None],
        **attrs: Unpack[NoAttrs],
    ) -> None:
        self._init_element(children, attrs)


class link(Element[NoChildren, HeadLinkAttrs]):
    void_element = True
    html_name = "link"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_HeadLinkAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


def _find_needed(component: type[BaseElement], theme: Any) -> Iterator[Any]:
    """Get the components of the catalog whose class this one has without its rules.

    ``ButtonLink`` has the class of ``Button``, for example. They are always loaded
    together, so the result does not depend on what else an application imports.
    """
    from .components import _CATALOG

    def get_rules(cls: Any) -> set[str]:
        own = getattr(cls, "styles", None) or {}
        rules = style(own.children[0], theme) if isinstance(own, style) else own
        keys = [key if isinstance(key, tuple) else (key,) for key in rules]
        return {str(name) for key in keys for name in key}

    bases = [x for x in component.__mro__ if x.__module__.startswith("ludic.catalog.")]
    names = {f".{name}" for x in bases for name in vars(x).get("classes", ())}
    names -= get_rules(component) if names else set()
    for other in [*_CATALOG] if names else ():
        name = f".{other.classes[0]}" if len(other.classes) == 1 else ""
        if name in names and name in get_rules(other):
            names.remove(name)
            yield other


class style(Generic[TTheme], BaseElement, GlobalStyles):
    html_name = "style"

    # Narrowed on purpose, see ``Element``.
    # ty: ignore[incompatible-mutable-override]
    children: tuple[GlobalStyles | Callable[[TTheme], GlobalStyles] | str]
    attrs: StyleAttrs  # ty: ignore[incompatible-mutable-override]

    def __init__(
        self,
        styles: GlobalStyles | Callable[[TTheme], GlobalStyles] | str | Template,
        theme: TTheme | None = None,
        **attrs: Unpack[_StyleAttrs[AttrText, None]],
    ) -> None:
        super().__init__(styles, **attrs)

        if isinstance(theme, Mapping):
            from .checks import StyleWarning, warn_caller

            message = "style got two dictionaries and uses only the first. Join them."
            warn_caller(message, StyleWarning)
        if theme:
            self.context["theme"] = theme

    def _expand_children(self, children: tuple[Any, ...]) -> tuple[Any, ...]:
        (styles,) = children
        return (format_css(styles) if type(styles) is Template else styles,)

    @classmethod
    def use(cls, styles: GlobalStyles | Callable[[TTheme], GlobalStyles]) -> Self:
        return cls(styles)

    @classmethod
    def from_components(
        cls,
        *components: type[BaseElement],
        theme: TTheme | None = None,
        **attrs: Unpack[_StyleAttrs[AttrText, None]],
    ) -> Self:
        """Create a style element with the styles of the given components.

        A component of the catalog that looks like another one, such as ``ButtonLink``
        like ``Button``, brings its styles too. The components that it has inside, or
        that it is a part of, have to be in the list.

        Args:
            *components: The components to collect the styles from.
            theme: The theme to render the styles with, the default theme if None.
            **attrs: Attributes of the style element, e.g. ``media`` or ``id``.
        """
        if attrs.get("type") is None:
            attrs["type"] = "text/css"
        needed = (item for x in components for item in _find_needed(x, theme))
        styles = from_components(*dict.fromkeys((*needed, *components)), theme=theme)
        return cls(styles, **attrs)

    @classmethod
    def load(
        cls,
        cache: bool = False,
        theme: TTheme | None = None,
        **attrs: Unpack[_StyleAttrs[AttrText, None]],
    ) -> Self:
        """Create a style element with the styles of all loaded components.

        Args:
            cache: Whether to cache the collected styles for every theme.
            theme: The theme to render the styles with, the default theme if None.
            **attrs: Attributes of the style element, e.g. ``media`` or ``id``.
                ``style.load(theme=dark, media="(prefers-color-scheme: dark)")``
                renders a stylesheet that applies only in dark mode.
        """
        if attrs.get("type") is None:
            attrs["type"] = "text/css"
        return cls(from_loaded(cache=cache, theme=theme), **attrs)

    def __getitem__(self, key: str | tuple[str, ...]) -> CSSProperties | GlobalStyles:
        return self.styles[key]

    def __iter__(self) -> Iterator[str | tuple[str, ...]]:
        return iter(self.styles.keys())

    def __len__(self) -> int:
        return len(self.styles)

    @property
    def styles(self) -> GlobalStyles:
        styles = self.children[0]
        if isinstance(styles, str):
            return {}
        elif isinstance(styles, Mapping):
            return styles
        else:
            theme: Any = get_context_theme(self.context)
            return styles(theme)

    @styles.setter
    def styles(self, value: GlobalStyles) -> None:
        self.children = (value,)

    def to_html(self) -> str:
        attributes = ""
        if formatted_attrs := self._format_attributes(is_html=True):
            attributes = f" {formatted_attrs}"

        if isinstance(self.children[0], str):
            css_styles = escape_css(self.children[0])
        elif isinstance(styles := self.styles, CachedStyles):
            css_styles = styles.css
        else:
            css_styles = format_styles(styles)

        return RenderedHTML(
            f"<{self.html_name}{attributes}>\n"
            f"{css_styles}\n"
            f"</{self.html_name}>"
        )  # fmt: off


# The types of scripts with a template for a library, in which values are texts.
# Unknown types are code, also "text/plain": sites that ask for a consent give this type
# to scripts and run them later.
_HTML_SCRIPT_RE: Final = re.compile(
    "html|template|handlebars|mustache|tmpl|markdown", re.IGNORECASE
)
_JS_SCRIPT_RE: Final = re.compile(
    r"(module|(text|application)/(x-)?(java|ecma|j|live)script[\d.]*)?\s*(;.*)?",
    re.IGNORECASE,
)


class script(Element[PrimitiveChildren | Template, ScriptAttrs]):
    """A script. Write code with values as a t-string.

    ``script(t"greet({name})")`` calls the function with a string, whatever the name
    is. Lists and dictionaries are written as JSON. Constant code can be also in
    ``JavaScript``, never put a value into it. Other texts are escaped for HTML, which
    does not make them safe here.

    With a type such as ``text/template``, it has HTML and the values are texts.
    """

    html_name = "script"

    def __init__(
        self,
        *children: Nested[PrimitiveChildren | Template | None],
        **attrs: Unpack[_ScriptAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    def has_code(self) -> bool:
        """Check if it has JavaScript or JSON, which it does unless the type is HTML."""
        return not _HTML_SCRIPT_RE.search(get_attr_text(self.attrs, "type"))

    def has_json(self) -> bool:
        """Check if it has data, which do not run."""
        return "json" in get_attr_text(self.attrs, "type").lower()

    def get_formatter(self, report: Callable[[str], None] | None = None) -> JSFormatter:
        """Get what writes the values in all children, which are one script."""
        is_json = self.has_json()
        is_known = is_json or _JS_SCRIPT_RE.fullmatch(get_attr_text(self.attrs, "type"))
        return JSFormatter(is_json, report, has_other_language=not is_known)

    def _expand_children(self, children: tuple[Any, ...]) -> tuple[Any, ...]:
        if not self.has_code():
            return super()._expand_children(children)

        formatter = self.get_formatter()

        def expand_child(child: Any) -> Any:
            if type(child) is Template:
                return JavaScript(formatter.format(child))
            # The name map is an element in this module.
            if is_expanded(type(child)):
                return [expand_child(item) for item in child]
            # The next value can be inside of a text that starts here.
            if isinstance(child, str | int | float):
                formatter.read(format_element(child))
            elif child is not None:
                formatter.reader.has_guessed = True
            return child

        return super()._expand_children(
            tuple([expand_child(item) for item in children])
        )


class noscript(_AnyElement):
    html_name = "noscript"


class meta(Element[NoChildren, MetaAttrs]):
    void_element = True
    html_name = "meta"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_MetaAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class head(Element[AnyChildren, NoAttrs]):
    html_name = "head"

    def __init__(
        self, *children: Nested[AnyChildren | None], **attrs: Unpack[NoAttrs]
    ) -> None:
        self._init_element(children, attrs)


class body(_AnyElement):
    html_name = "body"


class footer(_AnyElement):
    html_name = "footer"


class html(ElementStrict[head, body, HtmlTagAttrs]):
    html_header = "<!doctype html>"
    html_name = "html"

    def __init__(
        self,
        *children: *tuple[head, body],
        **attrs: Unpack[_HtmlTagAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class iframe(Element[NoChildren, IframeAttrs]):
    html_name = "iframe"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_IframeAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class article(_AnyElement):
    html_name = "article"


class address(_AnyElement):
    html_name = "address"


class caption(_AnyElement):
    html_name = "caption"


class col(Element[NoChildren, ColAttrs]):
    void_element = True
    html_name = "col"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_ColAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class colgroup(_AnyElement):
    html_name = "colgroup"


class area(Element[NoChildren, AreaAttrs]):
    void_element = True
    html_name = "area"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_AreaAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class aside(_AnyElement):
    html_name = "aside"


class source(Element[NoChildren, SourceAttrs]):
    void_element = True
    html_name = "source"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_SourceAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class audio(Element[AnyChildren, AudioAttrs]):
    html_name = "audio"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_AudioAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class base(Element[NoChildren, BaseAttrs]):
    void_element = True
    html_name = "base"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_BaseAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class bdi(_AnyElement):
    html_name = "bdi"


class bdo(_AnyElement):
    html_name = "bdo"


class canvas(Element[AnyChildren, CanvasAttrs]):
    html_name = "canvas"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_CanvasAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class data(Element[AnyChildren, DataAttrs]):
    html_name = "data"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_DataAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class datalist(_AnyElement):
    html_name = "datalist"


class details(Element[AnyChildren, DetailsAttrs]):
    html_name = "details"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_DetailsAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class dfn(_AnyElement):
    html_name = "dfn"


class dialog(Element[AnyChildren, DialogAttrs]):
    html_name = "dialog"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_DialogAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class embed(Element[NoChildren, EmbedAttrs]):
    void_element = True
    html_name = "embed"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_EmbedAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class figcaption(_AnyElement):
    html_name = "figcaption"


class figure(_AnyElement):
    html_name = "figure"


class hgroup(_ComplexElement):
    html_name = "hgroup"


class hrgroup(Element[AnyChildren, GlobalAttrs]):
    """Deprecated: a misspelled ``hgroup``, HTML has no such element."""

    html_name = "hrgroup"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        warnings.warn(
            "The hrgroup element does not exist in HTML and is deprecated, "
            "use hgroup instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        self._init_element(children, attrs)


class hr(_EmptyElement):
    void_element = True
    html_name = "hr"


class kbd(_AnyElement):
    html_name = "kbd"


class map(Element[AnyChildren, MapAttrs]):
    html_name = "map"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_MapAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class menu(_AnyElement):
    html_name = "menu"


class meter(Element[AnyChildren, MeterAttrs]):
    html_name = "meter"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_MeterAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class nav(_AnyElement):
    html_name = "nav"


class object(Element[AnyChildren, ObjectAttrs]):
    html_name = "object"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ObjectAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class param(Element[NoChildren, ParamAttrs]):
    void_element = True
    html_name = "param"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_ParamAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class picture(_AnyElement):
    html_name = "picture"


class progress(Element[AnyChildren, ProgressAttrs]):
    html_name = "progress"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ProgressAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class q(Element[AnyChildren, QAttrs]):
    html_name = "q"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_QAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class rp(_AnyElement):
    html_name = "rp"


class rt(_AnyElement):
    html_name = "rt"


class ruby(_AnyElement):
    html_name = "ruby"


class samp(_AnyElement):
    html_name = "samp"


class search(_AnyElement):
    html_name = "search"


class slot(Element[AnyChildren, SlotAttrs]):
    html_name = "slot"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_SlotAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class sub(_AnyElement):
    html_name = "sub"


class summary(_AnyElement):
    html_name = "summary"


class sup(_AnyElement):
    html_name = "sup"


class template(Element[AnyChildren, HtmlAttrs]):
    html_name = "template"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_HtmlAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class time(Element[AnyChildren, TimeAttrs]):
    html_name = "time"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_TimeAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class track(Element[NoChildren, TrackAttrs]):
    void_element = True
    html_name = "track"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_TrackAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class var(_AnyElement):
    html_name = "var"


class video(Element[AnyChildren, VideoAttrs]):
    html_name = "video"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_VideoAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class wbr(_EmptyElement):
    void_element = True
    html_name = "wbr"
