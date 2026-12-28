import warnings
from collections.abc import Callable, Iterator, Mapping
from string.templatelib import Template
from typing import Generic, Self, Unpack

from .attrs import (
    AreaAttrs,
    AreaAttrsOf,
    AttrText,
    AudioAttrs,
    AudioAttrsOf,
    BaseAttrs,
    BaseAttrsOf,
    BlockquoteAttrs,
    BlockquoteAttrsOf,
    ButtonAttrs,
    ButtonAttrsOf,
    CanvasAttrs,
    CanvasAttrsOf,
    CircleAttrs,
    CircleAttrsOf,
    ColAttrs,
    ColAttrsOf,
    DataAttrs,
    DataAttrsOf,
    DelAttrs,
    DelAttrsOf,
    DetailsAttrs,
    DetailsAttrsOf,
    DialogAttrs,
    DialogAttrsOf,
    EmbedAttrs,
    EmbedAttrsOf,
    FieldsetAttrs,
    FieldsetAttrsOf,
    FormAttrs,
    FormAttrsOf,
    GlobalAttrs,
    GlobalAttrsOf,
    HeadLinkAttrs,
    HeadLinkAttrsOf,
    HtmlAttrs,
    HtmlAttrsOf,
    HtmlTagAttrs,
    HtmlTagAttrsOf,
    HyperlinkAttrs,
    HyperlinkAttrsOf,
    IframeAttrs,
    IframeAttrsOf,
    ImgAttrs,
    ImgAttrsOf,
    InputAttrs,
    InputAttrsOf,
    InsAttrs,
    InsAttrsOf,
    LabelAttrs,
    LabelAttrsOf,
    LiAttrs,
    LiAttrsOf,
    LineAttrs,
    LineAttrsOf,
    MapAttrs,
    MapAttrsOf,
    MetaAttrs,
    MetaAttrsOf,
    MeterAttrs,
    MeterAttrsOf,
    NoAttrs,
    ObjectAttrs,
    ObjectAttrsOf,
    OlAttrs,
    OlAttrsOf,
    OptgroupAttrs,
    OptgroupAttrsOf,
    OptionAttrs,
    OptionAttrsOf,
    OutputAttrs,
    OutputAttrsOf,
    ParamAttrs,
    ParamAttrsOf,
    PathAttrs,
    PathAttrsOf,
    PolylineAttrs,
    PolylineAttrsOf,
    ProgressAttrs,
    ProgressAttrsOf,
    QAttrs,
    QAttrsOf,
    ScriptAttrs,
    ScriptAttrsOf,
    SelectAttrs,
    SelectAttrsOf,
    SlotAttrs,
    SlotAttrsOf,
    SourceAttrs,
    SourceAttrsOf,
    StyleAttrs,
    StyleAttrsOf,
    SvgAttrs,
    SvgAttrsOf,
    TdAttrs,
    TdAttrsOf,
    TextAreaAttrs,
    TextAreaAttrsOf,
    ThAttrs,
    ThAttrsOf,
    TimeAttrs,
    TimeAttrsOf,
    TrackAttrs,
    TrackAttrsOf,
    VideoAttrs,
    VideoAttrsOf,
)
from .base import BaseElement
from .elements import Element, ElementStrict
from .format import escape_css, format_css_template
from .styles import (
    format_styles,
    from_components,
    from_loaded,
)
from .styles.collect import CachedStyles
from .styles.types import TTheme
from .types import (
    AnyChildren,
    ComplexChildren,
    CSSProperties,
    GlobalStyles,
    Nested,
    NoChildren,
    PrimitiveChildren,
)


class div(Element[AnyChildren, GlobalAttrs]):
    html_name = "div"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class span(Element[AnyChildren, GlobalAttrs]):
    html_name = "span"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class main(Element[AnyChildren, GlobalAttrs]):
    html_name = "main"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class p(Element[AnyChildren, GlobalAttrs]):
    html_name = "p"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class a(Element[AnyChildren, HyperlinkAttrs]):
    html_name = "a"

    def __init__(
        self,
        *children: Nested[AnyChildren],
        **attrs: Unpack[HyperlinkAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class br(Element[NoChildren, GlobalAttrs]):
    void_element = True
    html_name = "br"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class button(Element[AnyChildren, ButtonAttrs]):
    html_name = "button"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[ButtonAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class label(Element[AnyChildren, LabelAttrs]):
    html_name = "label"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[LabelAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class td(Element[AnyChildren, TdAttrs]):
    html_name = "td"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[TdAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class th(Element[AnyChildren, ThAttrs]):
    html_name = "th"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[ThAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class tr(Element[ComplexChildren, GlobalAttrs]):
    html_name = "tr"

    def __init__(
        self,
        *children: Nested[ComplexChildren],
        **attrs: Unpack[GlobalAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class thead(Element[ComplexChildren, GlobalAttrs]):
    html_name = "thead"

    def __init__(
        self,
        *children: Nested[ComplexChildren],
        **attrs: Unpack[GlobalAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class tbody(Element[ComplexChildren, GlobalAttrs]):
    html_name = "tbody"

    def __init__(
        self,
        *children: Nested[ComplexChildren],
        **attrs: Unpack[GlobalAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class tfoot(Element[ComplexChildren, GlobalAttrs]):
    html_name = "tfoot"

    def __init__(
        self,
        *children: Nested[ComplexChildren],
        **attrs: Unpack[GlobalAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class table(Element[ComplexChildren, GlobalAttrs]):
    html_name = "table"

    def __init__(
        self,
        *children: Nested[ComplexChildren],
        **attrs: Unpack[GlobalAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class li(Element[AnyChildren, LiAttrs]):
    html_name = "li"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[LiAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class ul(Element[ComplexChildren, GlobalAttrs]):
    html_name = "ul"

    def __init__(
        self,
        *children: Nested[ComplexChildren],
        **attrs: Unpack[GlobalAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class ol(Element[ComplexChildren, OlAttrs]):
    html_name = "ol"

    def __init__(
        self, *children: Nested[ComplexChildren], **attrs: Unpack[OlAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class dt(Element[AnyChildren, GlobalAttrs]):
    html_name = "dt"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class dd(Element[AnyChildren, GlobalAttrs]):
    html_name = "dd"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class dl(Element[ComplexChildren, GlobalAttrs]):
    html_name = "dl"

    def __init__(
        self,
        *children: Nested[ComplexChildren],
        **attrs: Unpack[GlobalAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class section(Element[AnyChildren, GlobalAttrs]):
    html_name = "section"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class input(Element[NoChildren, InputAttrs]):
    void_element = True
    html_name = "input"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[InputAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class output(Element[AnyChildren, OutputAttrs]):
    html_name = "output"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[OutputAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class legend(Element[AnyChildren, GlobalAttrs]):
    html_name = "legend"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class option(Element[AnyChildren, OptionAttrs]):
    html_name = "option"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[OptionAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class selectedcontent(Element[NoChildren, GlobalAttrs]):
    """A copy of the selected option, filled in by the browser.

    It belongs into the ``button`` which is the first child of a ``select``.
    """

    html_name = "selectedcontent"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class optgroup(Element[AnyChildren, OptgroupAttrs]):
    html_name = "optgroup"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[OptgroupAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class select(Element[AnyChildren, SelectAttrs]):
    html_name = "select"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[SelectAttrsOf[AttrText]]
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
        *children: Nested[PrimitiveChildren | Template],
        **attrs: Unpack[TextAreaAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class fieldset(Element[AnyChildren, FieldsetAttrs]):
    html_name = "fieldset"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[FieldsetAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class form(Element[AnyChildren, FormAttrs]):
    html_name = "form"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[FormAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class img(Element[NoChildren, ImgAttrs]):
    void_element = True
    html_name = "img"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[ImgAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class svg(Element[AnyChildren, SvgAttrs]):
    html_name = "svg"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[SvgAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class circle(Element[AnyChildren, CircleAttrs]):
    html_name = "circle"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[CircleAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class line(Element[AnyChildren, LineAttrs]):
    html_name = "line"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[LineAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class path(Element[AnyChildren, PathAttrs]):
    html_name = "path"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[PathAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class polyline(Element[AnyChildren, PolylineAttrs]):
    html_name = "polyline"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[PolylineAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class b(Element[AnyChildren, GlobalAttrs]):
    html_name = "b"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class i(Element[AnyChildren, GlobalAttrs]):
    html_name = "i"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class s(Element[AnyChildren, GlobalAttrs]):
    html_name = "s"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class u(Element[AnyChildren, GlobalAttrs]):
    html_name = "u"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class strong(Element[AnyChildren, GlobalAttrs]):
    html_name = "strong"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class em(Element[AnyChildren, GlobalAttrs]):
    html_name = "em"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class mark(Element[AnyChildren, GlobalAttrs]):
    html_name = "mark"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class del_(Element[AnyChildren, DelAttrs]):
    html_name = "del"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[DelAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class ins(Element[AnyChildren, InsAttrs]):
    html_name = "ins"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[InsAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class header(Element[AnyChildren, GlobalAttrs]):
    html_name = "header"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class big(Element[AnyChildren, GlobalAttrs]):
    html_name = "big"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class small(Element[AnyChildren, GlobalAttrs]):
    html_name = "small"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class code(Element[AnyChildren, GlobalAttrs]):
    html_name = "code"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class pre(Element[AnyChildren, GlobalAttrs]):
    html_name = "pre"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class cite(Element[AnyChildren, GlobalAttrs]):
    html_name = "cite"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class blockquote(Element[AnyChildren, BlockquoteAttrs]):
    html_name = "blockquote"

    def __init__(
        self,
        *children: Nested[AnyChildren],
        **attrs: Unpack[BlockquoteAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class abbr(Element[AnyChildren, GlobalAttrs]):
    html_name = "abbr"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class h1(Element[AnyChildren, GlobalAttrs]):
    html_name = "h1"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class h2(Element[AnyChildren, GlobalAttrs]):
    html_name = "h2"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class h3(Element[AnyChildren, GlobalAttrs]):
    html_name = "h3"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class h4(Element[AnyChildren, GlobalAttrs]):
    html_name = "h4"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class h5(Element[AnyChildren, GlobalAttrs]):
    html_name = "h5"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class h6(Element[AnyChildren, GlobalAttrs]):
    html_name = "h6"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class title(Element[PrimitiveChildren | Template, NoAttrs]):
    """The title of the document.

    A t-string may contain only text. Types cannot check that, and browsers show
    the tags of an element inside of it as text.
    """

    html_name = "title"

    def __init__(
        self, *children: Nested[PrimitiveChildren | Template], **attrs: Unpack[NoAttrs]
    ) -> None:
        self._init_element(children, attrs)


class link(Element[NoChildren, HeadLinkAttrs]):
    void_element = True
    html_name = "link"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[HeadLinkAttrsOf[AttrText]]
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
        **attrs: Unpack[StyleAttrsOf[AttrText]],
    ) -> None:
        if isinstance(styles, Template):
            styles = format_css_template(styles)
        super().__init__(styles, **attrs)

        if theme:
            self.context["theme"] = theme

    @classmethod
    def use(cls, styles: GlobalStyles | Callable[[TTheme], GlobalStyles]) -> Self:
        return cls(styles)

    @classmethod
    def from_components(
        cls,
        *components: type[BaseElement],
        theme: TTheme | None = None,
        **attrs: Unpack[StyleAttrsOf[AttrText]],
    ) -> Self:
        """Create a style element with the styles of the given components.

        Args:
            *components: The components to collect the styles from.
            theme: The theme to render the styles with, the default theme if None.
            **attrs: Attributes of the style element, e.g. ``media`` or ``id``.
        """
        attrs.setdefault("type", "text/css")
        return cls(from_components(*components, theme=theme), **attrs)

    @classmethod
    def load(
        cls,
        cache: bool = False,
        theme: TTheme | None = None,
        **attrs: Unpack[StyleAttrsOf[AttrText]],
    ) -> Self:
        """Create a style element with the styles of all loaded components.

        Args:
            cache: Whether to cache the collected styles for every theme.
            theme: The theme to render the styles with, the default theme if None.
            **attrs: Attributes of the style element, e.g. ``media`` or ``id``.
                ``style.load(theme=dark, media="(prefers-color-scheme: dark)")``
                renders a stylesheet that applies only in dark mode.
        """
        attrs.setdefault("type", "text/css")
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
            return styles(self.context["theme"])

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

        return (
            f"<{self.html_name}{attributes}>\n"
            f"{css_styles}\n"
            f"</{self.html_name}>"
        )  # fmt: off


class script(Element[PrimitiveChildren, ScriptAttrs]):
    html_name = "script"

    def __init__(
        self,
        *children: Nested[PrimitiveChildren],
        **attrs: Unpack[ScriptAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class noscript(Element[AnyChildren, GlobalAttrs]):
    html_name = "noscript"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class meta(Element[NoChildren, MetaAttrs]):
    void_element = True
    html_name = "meta"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[MetaAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class head(Element[AnyChildren, NoAttrs]):
    html_name = "head"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[NoAttrs]
    ) -> None:
        self._init_element(children, attrs)


class body(Element[AnyChildren, GlobalAttrs]):
    html_name = "body"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class footer(Element[AnyChildren, GlobalAttrs]):
    html_name = "footer"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class html(ElementStrict[head, body, HtmlTagAttrs]):
    html_header = "<!doctype html>"
    html_name = "html"

    def __init__(
        self, *children: *tuple[head, body], **attrs: Unpack[HtmlTagAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class iframe(Element[NoChildren, IframeAttrs]):
    html_name = "iframe"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[IframeAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class article(Element[AnyChildren, GlobalAttrs]):
    html_name = "article"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class address(Element[AnyChildren, GlobalAttrs]):
    html_name = "address"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class caption(Element[AnyChildren, GlobalAttrs]):
    html_name = "caption"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class col(Element[NoChildren, ColAttrs]):
    void_element = True
    html_name = "col"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[ColAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class colgroup(Element[AnyChildren, GlobalAttrs]):
    html_name = "colgroup"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class area(Element[NoChildren, AreaAttrs]):
    void_element = True
    html_name = "area"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[AreaAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class aside(Element[AnyChildren, GlobalAttrs]):
    html_name = "aside"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class source(Element[NoChildren, SourceAttrs]):
    void_element = True
    html_name = "source"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[SourceAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class audio(Element[AnyChildren, AudioAttrs]):
    html_name = "audio"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[AudioAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class base(Element[NoChildren, BaseAttrs]):
    void_element = True
    html_name = "base"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[BaseAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class bdi(Element[AnyChildren, GlobalAttrs]):
    html_name = "bdi"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class bdo(Element[AnyChildren, GlobalAttrs]):
    html_name = "bdo"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class canvas(Element[AnyChildren, CanvasAttrs]):
    html_name = "canvas"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[CanvasAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class data(Element[AnyChildren, DataAttrs]):
    html_name = "data"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[DataAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class datalist(Element[AnyChildren, GlobalAttrs]):
    html_name = "datalist"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class details(Element[AnyChildren, DetailsAttrs]):
    html_name = "details"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[DetailsAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class dfn(Element[AnyChildren, GlobalAttrs]):
    html_name = "dfn"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class dialog(Element[AnyChildren, DialogAttrs]):
    html_name = "dialog"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[DialogAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class embed(Element[NoChildren, EmbedAttrs]):
    void_element = True
    html_name = "embed"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[EmbedAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class figcaption(Element[AnyChildren, GlobalAttrs]):
    html_name = "figcaption"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class figure(Element[AnyChildren, GlobalAttrs]):
    html_name = "figure"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class hgroup(Element[ComplexChildren, GlobalAttrs]):
    html_name = "hgroup"

    def __init__(
        self,
        *children: Nested[ComplexChildren],
        **attrs: Unpack[GlobalAttrsOf[AttrText]],
    ) -> None:
        self._init_element(children, attrs)


class hrgroup(Element[AnyChildren, GlobalAttrs]):
    """Deprecated: a misspelled ``hgroup``, HTML has no such element."""

    html_name = "hrgroup"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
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
        self, *children: NoChildren, **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class kbd(Element[AnyChildren, GlobalAttrs]):
    html_name = "kbd"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class map(Element[AnyChildren, MapAttrs]):
    html_name = "map"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[MapAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class menu(Element[AnyChildren, GlobalAttrs]):
    html_name = "menu"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class meter(Element[AnyChildren, MeterAttrs]):
    html_name = "meter"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[MeterAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class nav(Element[AnyChildren, GlobalAttrs]):
    html_name = "nav"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class object(Element[AnyChildren, ObjectAttrs]):
    html_name = "object"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[ObjectAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class param(Element[NoChildren, ParamAttrs]):
    void_element = True
    html_name = "param"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[ParamAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class picture(Element[AnyChildren, GlobalAttrs]):
    html_name = "picture"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class progress(Element[AnyChildren, ProgressAttrs]):
    html_name = "progress"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[ProgressAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class q(Element[AnyChildren, QAttrs]):
    html_name = "q"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[QAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class rp(Element[AnyChildren, GlobalAttrs]):
    html_name = "rp"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class rt(Element[AnyChildren, GlobalAttrs]):
    html_name = "rt"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class ruby(Element[AnyChildren, GlobalAttrs]):
    html_name = "ruby"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class samp(Element[AnyChildren, GlobalAttrs]):
    html_name = "samp"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class search(Element[AnyChildren, GlobalAttrs]):
    html_name = "search"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class slot(Element[AnyChildren, SlotAttrs]):
    html_name = "slot"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[SlotAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class sub(Element[AnyChildren, GlobalAttrs]):
    html_name = "sub"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class summary(Element[AnyChildren, GlobalAttrs]):
    html_name = "summary"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class sup(Element[AnyChildren, GlobalAttrs]):
    html_name = "sup"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class template(Element[AnyChildren, HtmlAttrs]):
    html_name = "template"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[HtmlAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class time(Element[AnyChildren, TimeAttrs]):
    html_name = "time"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[TimeAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class track(Element[NoChildren, TrackAttrs]):
    void_element = True
    html_name = "track"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[TrackAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class var(Element[AnyChildren, GlobalAttrs]):
    html_name = "var"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class video(Element[AnyChildren, VideoAttrs]):
    html_name = "video"

    def __init__(
        self, *children: Nested[AnyChildren], **attrs: Unpack[VideoAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)


class wbr(Element[NoChildren, GlobalAttrs]):
    void_element = True
    html_name = "wbr"

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[GlobalAttrsOf[AttrText]]
    ) -> None:
        self._init_element(children, attrs)
