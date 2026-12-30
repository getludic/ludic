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
    CircleAttrs,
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
    LineAttrs,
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
    PathAttrs,
    PolylineAttrs,
    ProgressAttrs,
    QAttrs,
    ScriptAttrs,
    SelectAttrs,
    SlotAttrs,
    SourceAttrs,
    StyleAttrs,
    SvgAttrs,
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
    _CircleAttrs,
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
    _LineAttrs,
    _MapAttrs,
    _MetaAttrs,
    _MeterAttrs,
    _ObjectAttrs,
    _OlAttrs,
    _OptgroupAttrs,
    _OptionAttrs,
    _OutputAttrs,
    _ParamAttrs,
    _PathAttrs,
    _PolylineAttrs,
    _ProgressAttrs,
    _QAttrs,
    _ScriptAttrs,
    _SelectAttrs,
    _SlotAttrs,
    _SourceAttrs,
    _StyleAttrs,
    _SvgAttrs,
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


class div(Element[AnyChildren, GlobalAttrs]):
    html_name = "div"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class span(Element[AnyChildren, GlobalAttrs]):
    html_name = "span"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class main(Element[AnyChildren, GlobalAttrs]):
    html_name = "main"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class p(Element[AnyChildren, GlobalAttrs]):
    html_name = "p"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class a(Element[AnyChildren, HyperlinkAttrs]):
    html_name = "a"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_HyperlinkAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class br(Element[NoChildren, GlobalAttrs]):
    void_element = True
    html_name = "br"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_GlobalAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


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


class tr(Element[ComplexChildren, GlobalAttrs]):
    html_name = "tr"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class thead(Element[ComplexChildren, GlobalAttrs]):
    html_name = "thead"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class tbody(Element[ComplexChildren, GlobalAttrs]):
    html_name = "tbody"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class tfoot(Element[ComplexChildren, GlobalAttrs]):
    html_name = "tfoot"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class table(Element[ComplexChildren, GlobalAttrs]):
    html_name = "table"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class li(Element[AnyChildren, LiAttrs]):
    html_name = "li"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_LiAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class ul(Element[ComplexChildren, GlobalAttrs]):
    html_name = "ul"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class ol(Element[ComplexChildren, OlAttrs]):
    html_name = "ol"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_OlAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class dt(Element[AnyChildren, GlobalAttrs]):
    html_name = "dt"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class dd(Element[AnyChildren, GlobalAttrs]):
    html_name = "dd"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class dl(Element[ComplexChildren, GlobalAttrs]):
    html_name = "dl"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class section(Element[AnyChildren, GlobalAttrs]):
    html_name = "section"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class legend(Element[AnyChildren, GlobalAttrs]):
    html_name = "legend"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class option(Element[AnyChildren, OptionAttrs]):
    html_name = "option"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_OptionAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class selectedcontent(Element[NoChildren, GlobalAttrs]):
    """A copy of the selected option, filled in by the browser.

    It belongs into the ``button`` which is the first child of a ``select``.
    """

    html_name = "selectedcontent"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_GlobalAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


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


class svg(Element[AnyChildren, SvgAttrs]):
    html_name = "svg"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_SvgAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class circle(Element[AnyChildren, CircleAttrs]):
    html_name = "circle"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_CircleAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class line(Element[AnyChildren, LineAttrs]):
    html_name = "line"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_LineAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class path(Element[AnyChildren, PathAttrs]):
    html_name = "path"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_PathAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class polyline(Element[AnyChildren, PolylineAttrs]):
    html_name = "polyline"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_PolylineAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class b(Element[AnyChildren, GlobalAttrs]):
    html_name = "b"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class i(Element[AnyChildren, GlobalAttrs]):
    html_name = "i"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class s(Element[AnyChildren, GlobalAttrs]):
    html_name = "s"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class u(Element[AnyChildren, GlobalAttrs]):
    html_name = "u"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class strong(Element[AnyChildren, GlobalAttrs]):
    html_name = "strong"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class em(Element[AnyChildren, GlobalAttrs]):
    html_name = "em"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class mark(Element[AnyChildren, GlobalAttrs]):
    html_name = "mark"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class header(Element[AnyChildren, GlobalAttrs]):
    html_name = "header"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class big(Element[AnyChildren, GlobalAttrs]):
    html_name = "big"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class small(Element[AnyChildren, GlobalAttrs]):
    html_name = "small"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class code(Element[AnyChildren, GlobalAttrs]):
    html_name = "code"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class pre(Element[AnyChildren, GlobalAttrs]):
    html_name = "pre"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class cite(Element[AnyChildren, GlobalAttrs]):
    html_name = "cite"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class blockquote(Element[AnyChildren, BlockquoteAttrs]):
    html_name = "blockquote"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_BlockquoteAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class abbr(Element[AnyChildren, GlobalAttrs]):
    html_name = "abbr"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class h1(Element[AnyChildren, GlobalAttrs]):
    html_name = "h1"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class h2(Element[AnyChildren, GlobalAttrs]):
    html_name = "h2"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class h3(Element[AnyChildren, GlobalAttrs]):
    html_name = "h3"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class h4(Element[AnyChildren, GlobalAttrs]):
    html_name = "h4"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class h5(Element[AnyChildren, GlobalAttrs]):
    html_name = "h5"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class h6(Element[AnyChildren, GlobalAttrs]):
    html_name = "h6"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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

        Args:
            *components: The components to collect the styles from.
            theme: The theme to render the styles with, the default theme if None.
            **attrs: Attributes of the style element, e.g. ``media`` or ``id``.
        """
        if attrs.get("type") is None:
            attrs["type"] = "text/css"
        return cls(from_components(*components, theme=theme), **attrs)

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


class noscript(Element[AnyChildren, GlobalAttrs]):
    html_name = "noscript"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class body(Element[AnyChildren, GlobalAttrs]):
    html_name = "body"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class footer(Element[AnyChildren, GlobalAttrs]):
    html_name = "footer"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class article(Element[AnyChildren, GlobalAttrs]):
    html_name = "article"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class address(Element[AnyChildren, GlobalAttrs]):
    html_name = "address"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class caption(Element[AnyChildren, GlobalAttrs]):
    html_name = "caption"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class col(Element[NoChildren, ColAttrs]):
    void_element = True
    html_name = "col"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_ColAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class colgroup(Element[AnyChildren, GlobalAttrs]):
    html_name = "colgroup"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class area(Element[NoChildren, AreaAttrs]):
    void_element = True
    html_name = "area"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_AreaAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class aside(Element[AnyChildren, GlobalAttrs]):
    html_name = "aside"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class bdi(Element[AnyChildren, GlobalAttrs]):
    html_name = "bdi"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class bdo(Element[AnyChildren, GlobalAttrs]):
    html_name = "bdo"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class datalist(Element[AnyChildren, GlobalAttrs]):
    html_name = "datalist"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class details(Element[AnyChildren, DetailsAttrs]):
    html_name = "details"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_DetailsAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class dfn(Element[AnyChildren, GlobalAttrs]):
    html_name = "dfn"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class figcaption(Element[AnyChildren, GlobalAttrs]):
    html_name = "figcaption"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class figure(Element[AnyChildren, GlobalAttrs]):
    html_name = "figure"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class hgroup(Element[ComplexChildren, GlobalAttrs]):
    html_name = "hgroup"

    def __init__(
        self,
        *children: Nested[ComplexChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class hr(Element[NoChildren, GlobalAttrs]):
    void_element = True
    html_name = "hr"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_GlobalAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)


class kbd(Element[AnyChildren, GlobalAttrs]):
    html_name = "kbd"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class map(Element[AnyChildren, MapAttrs]):
    html_name = "map"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_MapAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class menu(Element[AnyChildren, GlobalAttrs]):
    html_name = "menu"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class meter(Element[AnyChildren, MeterAttrs]):
    html_name = "meter"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_MeterAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class nav(Element[AnyChildren, GlobalAttrs]):
    html_name = "nav"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class picture(Element[AnyChildren, GlobalAttrs]):
    html_name = "picture"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class rp(Element[AnyChildren, GlobalAttrs]):
    html_name = "rp"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class rt(Element[AnyChildren, GlobalAttrs]):
    html_name = "rt"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class ruby(Element[AnyChildren, GlobalAttrs]):
    html_name = "ruby"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class samp(Element[AnyChildren, GlobalAttrs]):
    html_name = "samp"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class search(Element[AnyChildren, GlobalAttrs]):
    html_name = "search"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class slot(Element[AnyChildren, SlotAttrs]):
    html_name = "slot"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_SlotAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class sub(Element[AnyChildren, GlobalAttrs]):
    html_name = "sub"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class summary(Element[AnyChildren, GlobalAttrs]):
    html_name = "summary"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class sup(Element[AnyChildren, GlobalAttrs]):
    html_name = "sup"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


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


class var(Element[AnyChildren, GlobalAttrs]):
    html_name = "var"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class video(Element[AnyChildren, VideoAttrs]):
    html_name = "video"

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_VideoAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class wbr(Element[NoChildren, GlobalAttrs]):
    void_element = True
    html_name = "wbr"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_GlobalAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)
