from typing import Any, Literal, Never, NotRequired, Unpack, override

try:
    from pygments import highlight
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import get_lexer_by_name

    pygments_loaded = True
except ImportError:
    pygments_loaded = False

from ludic.attrs import (
    AttrText,
    GlobalAttrs,
    _GlobalAttrs,
    _LinkedAttrs,
)
from ludic.components import Component
from ludic.format import format_attr_value
from ludic.html import a, button, code, div, p, pre, span, style
from ludic.types import (
    AnyChildren,
    Nested,
    Safe,
)

from . import shared
from .utils import add_line_numbers, remove_whitespaces


class _LinkAttrs[T: AttrText, N: Literal[None]](_LinkedAttrs[T, N]):
    to: T
    external: NotRequired[bool | N]


class LinkAttrsOf[T: AttrText](_LinkAttrs[T, Never]):
    pass


class LinkAttrs(LinkAttrsOf[str]):
    pass


class Link(Component[AnyChildren, LinkAttrs]):
    """Simple component simulating a link.

    The main difference between :class:`Link` and :class:`a` is that this component
    automatically adds the ``target="_blank"`` attribute to the link if the link
    points to an external resource. This can be overridden by setting the
    ``external`` attribute to ``False``, or with your own ``target``.

    Example usage:

        Link("Hello, World!", to="https://example.com")

    Mark the link to the current page with ``aria_current="page"``. It takes the other
    attributes of :class:`a` too, only the address is ``to`` and not ``href``.
    """

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_LinkAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> a:
        to = self.attrs.get("to")
        attrs: dict[str, Any] = {"href": "", **self.attrs_for(a)}
        attrs["href"] = "#" if to is None else to

        external = self.attrs.get("external")
        if external is None:
            external = format_attr_value("href", attrs["href"]).startswith("http")
        if external and attrs.get("target") is None:
            attrs["target"] = "_blank"

        return a(*self.children, **attrs)


class Paragraph(Component[AnyChildren, GlobalAttrs]):
    """Simple component simulating a paragraph.

    There is basically just an alias for the :class:`p` element.

    Example usage:

        Paragraph(t"Hello, {b("World")}!")
    """

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> p:
        return p(*self.children, **self.attrs)


class Code(Component[str, GlobalAttrs]):
    """Simple component simulating a code block.

    Example usage:

        Code("print('Hello, World!')")
    """

    classes = ["code"]
    styles = style.use(
        lambda theme: {
            ".code": shared.get_code(theme),
        }
    )

    def __init__(
        self,
        *children: Nested[str | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> code:
        return code(*self.children, **self.attrs)


_COPY_CODE = (
    'const code = this.closest(".code-block").querySelector("pre").cloneNode(true);'
    'code.querySelectorAll(".line-number").forEach((number) => number.remove());'
    "navigator.clipboard.writeText(code.textContent).then(() => {"
    'this.textContent = "Copied";'
    'setTimeout(() => { this.textContent = "Copy"; }, 1500);'
    "});"
)


class _CodeBlockAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    language: str | N
    line_numbers: bool | N
    remove_whitespaces: bool | N
    copy_button: bool | N
    label: T | N


class CodeBlockAttrsOf[T: AttrText](_CodeBlockAttrs[T, Never], total=False):
    pass


class CodeBlockAttrs(CodeBlockAttrsOf[str], total=False):
    pass


class CodeBlock(Component[str, CodeBlockAttrs]):
    """Simple component simulating a code block.

    With ``copy_button=True``, the block has a button copying the code to the
    clipboard, without the line numbers. A ``label``, such as a file name, is
    shown above the code.

    Example usage:

        CodeBlock(
            "print('Hello, World!')",
            language="python",
            label="hello.py",
            copy_button=True,
        )
    """

    classes = ["code-block"]
    styles = style.use(
        lambda theme: {
            ".code-block": shared.get_code_block(theme),
            "div.code-block": {
                "position": "relative",
                "padding": "0",
            },
            "div.code-block > pre": {
                "padding-block": theme.sizes.m,
                "padding-inline": theme.sizes.l,
                "color": "inherit",
                "flex": "auto",
            },
            # A place for the button next to the code. If the longest line needs it, the
            # place wraps and is above the code, so no letter can get below the button.
            # Only the browser knows it, because it depends on the font and the place.
            "div.code-block:has(> pre:first-child + .copy-button)": {
                "display": "flex",
                "flex-wrap": "wrap-reverse",
            },
            "div.code-block:has(> pre:first-child + .copy-button)::after": {
                "content": "''",
                "inline-size": f"calc({theme.sizes.xxxxl * 1.6} - {theme.sizes.l})",
                "block-size": (
                    f"calc(1.3em + {theme.sizes.xxs} + 2 * {theme.sizes.xxxxs}"
                    f" - {theme.sizes.m})"
                ),
            },
            ".code-block > .code-block-label": {
                "padding-block": theme.sizes.xxs,
                "padding-inline": theme.sizes.l,
                "border-block-end": (
                    f"{theme.borders.thin} solid "
                    f"{theme.code.background_color.lighten(1)}"
                ),
                "color": theme.code.line_number_color,
                "font-family": theme.fonts.monospace,
                "font-size": "0.8em",
            },
            ".code-block > .code-block-label:has(~ .copy-button)": {
                "padding-inline-end": theme.sizes.xxxxl * 1.6,
            },
            ".code-block > .copy-button": {
                "position": "absolute",
                "top": theme.sizes.xxs,
                "right": theme.sizes.xxs,
                "padding": f"{theme.sizes.xxxxs} {theme.sizes.xxs}",
                "border": (
                    f"{theme.borders.thin} solid "
                    f"{theme.code.background_color.lighten(2)}"
                ),
                "border-radius": theme.rounding.normal,
                "background-color": theme.code.background_color,
                "color": theme.code.color,
                "font-family": theme.fonts.primary,
                "font-size": "0.75em",
                "line-height": 1.4,
                "cursor": "pointer",
                "opacity": "0.75",
            },
            (
                ".code-block > .copy-button:hover",
                ".code-block > .copy-button:focus-visible",
            ): {
                "opacity": "1",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[str | None],
        **attrs: Unpack[_CodeBlockAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    def _get_line_number_span(self, line: str) -> str:
        return str(
            span(
                line,
                classes=["line-number"],
                style={
                    "color": self.theme.code.line_number_color,
                    "user-select": "none",
                },
            )
        )

    @override
    def render(self) -> pre | div:
        content = "".join(child for child in self.children if child is not None)
        append_line_numbers = self.attrs.get("line_numbers")
        if append_line_numbers is None:
            append_line_numbers = self.theme.code.line_numbers

        if self.attrs.get("remove_whitespaces") in (None, True):
            content = remove_whitespaces(content)

        if pygments_loaded and (language := self.attrs.get("language")):
            lexer = get_lexer_by_name(language)
            formatter = HtmlFormatter(
                noclasses=True,
                nobackground=True,
                nowrap=True,
                style=self.theme.code.style,
            )
            highlighted_content = highlight(content, lexer, formatter)

            if append_line_numbers:
                highlighted_content = add_line_numbers(
                    highlighted_content, apply_fun=self._get_line_number_span
                )

            code_content: str = Safe(highlighted_content)
        else:
            code_content = content

        label = self.attrs.get("label")
        copy_button = self.attrs.get("copy_button", False)
        if not label and not copy_button:
            return pre(code_content, **self.attrs_for(pre))

        parts: list[div | pre | button] = []
        if label:
            parts.append(div(label, classes=["code-block-label"]))
        parts.append(pre(code_content))
        if copy_button:
            parts.append(
                button(
                    "Copy",
                    type="button",
                    classes=["copy-button"],
                    aria_label="Copy code",
                    on_click=_COPY_CODE,
                )
            )
        return div(*parts, **self.attrs_for(div))
