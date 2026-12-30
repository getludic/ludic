import re
from collections.abc import Iterable, Iterator
from html import unescape
from itertools import groupby
from typing import Literal, Never, Unpack, override

from ludic.attrs import AttrText, _GlobalAttrs
from ludic.base import BaseElement
from ludic.components import Component, _get_list
from ludic.html import a, blockquote, div, footer, p, style
from ludic.types import AnyChildren, Nested, Safe
from ludic.utils import NOT_IN_P, get_tag

from . import shared


class _QuoteAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    source_url: T | N
    source_text: T | N


class QuoteAttrsOf[T: AttrText](_QuoteAttrs[T, Never], total=False):
    pass


class QuoteAttrs(QuoteAttrsOf[str], total=False):
    pass


_MARKS = tuple("\"'“”„‟‘’‚‛«»‹›「『")
_TEXT = ".quote:not(.no-marks) > blockquote > p"
# In front of the source, and not of a number such as "-5"
_DASH = re.compile(r"\s*([—–―]|-+(?![\d-]))")


def _get_tag(child: object) -> str | None:
    if isinstance(child, Safe):
        start = re.match(r"\s*<(\w+)", child)
        return start and start[1].lower()
    return get_tag(type(child))


def _is_block(child: object) -> bool:
    """Check if the child cannot be in a paragraph."""
    return _get_tag(child) in NOT_IN_P


def _get_text(child: object) -> str:
    if isinstance(child, BaseElement):
        return "".join(map(_get_text, child.children))
    if isinstance(child, Safe):
        return unescape(re.sub(r"<[^<>]*>", "", child))
    return "" if child is None else str(child)


def _has_marks(child: object) -> bool:
    """Check if the text begins with a quotation mark."""
    while isinstance(child, BaseElement):
        if _get_tag(child) == "q":
            return True
        child = child.children[0] if child.children else ""
    return _get_text(child).lstrip().startswith(_MARKS)


def _create_blocks(children: Iterable[AnyChildren]) -> Iterator[AnyChildren]:
    """Put texts and what is in a line with them to paragraphs."""
    parts: list[AnyChildren | None] = []  # None ends a paragraph
    for child in children:
        if _is_block(child):
            parts += [None, child, None]
        elif isinstance(child, str):
            # Keep the type of the text, e.g. Safe stays Safe.
            for index, text in enumerate(child.split("\n\n")):
                parts += [None, type(child)(text)] if index else [type(child)(text)]
        elif child is not None:
            parts.append(child)
    for is_end, group in groupby(parts, lambda part: part is None):
        line = [part for part in group if part is not None]
        if is_end:
            continue
        if _is_block(line[0]):
            yield line[0]
        elif any(not isinstance(part, str) or part.strip() for part in line):
            yield p(*line)


def _get_source(blocks: list[AnyChildren]) -> BaseElement | None:
    """Get the last block as a footer if it says who it was."""
    if len(blocks) < 2 or not isinstance(last := blocks[-1], BaseElement):
        return None
    if _get_tag(last) == "footer":
        return last
    tags = [get_tag(type(x)) for x in last.children if _get_text(x).strip()]
    # In a conversation, the block before begins with a dash too
    before, text = map(_get_text, blocks[-2:])
    has_dash = _DASH.match(text) and not _DASH.match(before)
    if _get_tag(last) != "p" or not (has_dash or tags == ["cite"]):
        return None
    return footer(*last.children, **last.attrs) if type(last) is p else footer(last)


class Quote(Component[AnyChildren, QuoteAttrs]):
    """What somebody said, in the quotation marks of the language of the page.

    Example usage:

        Quote("Simple is better than complex.", source_text="Tim Peters")

    A text that begins with a quotation mark gets no other ones.
    A blank line in the text starts a new paragraph. Elements such as ``p`` and ``ul``
    stay as they are.

    Without ``source_text`` and ``source_url``, the last child is the source if it is
    a ``footer`` or a ``cite``, or if it begins with a dash:

        Quote(p("Simple is better than complex."), p("— Tim Peters"))

    The attributes go to the ``div`` around the quote and its source.
    """

    classes = ["quote"]
    styles = style.use(
        lambda theme: {
            ".quote": {
                "blockquote": shared.get_quote(theme),
                "footer": {
                    "margin-block-start": theme.sizes.xxs,
                    "font-size": "0.9em",
                    "color": theme.colors.text.lighten(1),
                },
                "footer a": {
                    "color": theme.colors.text.darken(1),
                },
            },
            f"{shared.SMALL_QUOTE} .quote blockquote": {"font-size": "1em"},
            f"{_TEXT}:first-child::before": {"content": "open-quote"},
            f"{_TEXT}:last-child::after": {"content": "close-quote"},
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_QuoteAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        url, source = self.attrs.get("source_url"), self.attrs.get("source_text")
        blocks = [*_create_blocks(self.children)]
        last = _get_source(blocks) if url is None and source is None else None
        if last is not None:
            blocks.pop()
        children: list[BaseElement] = [blockquote(*blocks)]
        attrs = self.attrs_for(div)
        # The marks are in the first and the last paragraph
        if blocks and (
            _has_marks(blocks[0]) or {_get_tag(blocks[x]) for x in (0, -1)} != {"p"}
        ):
            attrs["classes"] = [*_get_list(attrs.get("classes")), "no-marks"]
        if url:
            link = a(url, href=url)
            children.append(footer("Source: " if source is None else source, link))
        elif source:
            children.append(footer(source))
        elif last is not None:
            children.append(last)
        return div(*children, **attrs)
