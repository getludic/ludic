"""The part of CSS that decides about the colors of a text, for tests of contrast.

It finds the colors that a browser would use for the elements of a page. A selector that
it does not know raises an error instead of being skipped.
"""

import re
from collections.abc import Iterator
from functools import cache
from html.parser import HTMLParser
from typing import Any

from ludic.styles.types import Color

type RGB = tuple[float, ...]
type Rule = tuple[str, dict[str, str]]
type Specificity = tuple[int, int, int]

COMPOUND = re.compile(
    r"(?P<tag>\*|[\w-]+)|\.(?P<cls>[\w-]+)|\[(?P<attr>[\w-]+)(?:=(?P<value>[\w-]+))?\]"
    r"|(?P<element>::[\w-]+)|:(?P<pseudo>[\w-]+)(?:\((?P<args>(?:[^()]|\([^()]*\))*)\))?"
)
HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
STATES = {"hover": {"hover"}, "focus": {"focus", "focus-visible"}}
VOID_ELEMENTS = {"br", "hr", "img", "input", "link", "meta"}
# Rules without these cannot change the colors of a text or the underline of a link.
PROPERTIES = {
    "color",
    "background",
    "background-color",
    "background-image",
    "opacity",
    "text-decoration",
    "text-decoration-thickness",
}


class Node:
    def __init__(self, tag: str, attrs: dict[str, str], parent: "Node | None") -> None:
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children: list[Node] = []
        self.text = ""
        self.previous = parent.children[-1] if parent and parent.children else None
        if parent:
            parent.children.append(self)

    def walk(self) -> Iterator["Node"]:
        yield self
        for child in self.children:
            yield from child.walk()

    def __repr__(self) -> str:
        name = ".".join([self.tag, *self.attrs.get("class", "").split()])
        if self.parent and self.parent.tag != "body":
            return f"{self.parent!r} > {name}"
        return name


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.root = self.node = Node("root", {}, None)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, {key: value or "" for key, value in attrs}, self.node)
        if "placeholder" in node.attrs:
            Node("::placeholder", {}, node).text = node.attrs["placeholder"]
        if tag == "input":
            node.text = node.attrs.get("value", "")
        if tag not in VOID_ELEMENTS:
            self.node = node

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID_ELEMENTS:
            assert self.node.tag == tag and self.node.parent
            self.node = self.node.parent

    def handle_data(self, data: str) -> None:
        self.node.text += data.strip()


def parse_html(html: str) -> Node:
    parser = _Parser()
    parser.feed(html)
    return parser.root


def parse_declarations(text: str) -> dict[str, str]:
    pairs = (item.split(":", 1) for item in text.split(";") if item.strip())
    return {key.strip(): value.strip() for key, value in pairs}


def parse_css(css: str) -> list[Rule]:
    """Read the output of ``format_styles``, which has one rule on every line."""
    rules = []
    for line in css.splitlines():
        selector, _, declarations = line.partition(" { ")
        rule = parse_declarations(declarations.rstrip(" }"))
        if not selector.startswith("@") and rule.keys() & PROPERTIES:
            rules.append((selector, rule))
    return rules


@cache
def _split_selector(selector: str) -> list[tuple[str, str]]:
    """Get pairs of a combinator and the compound selector after it."""
    parts = re.findall(r"(?:\([^()]*(?:\([^()]*\)[^()]*)*\)|[^\s()])+", selector)
    result: list[tuple[str, str]] = []
    combinator = " "
    for part in parts:
        if part in (">", "+"):
            combinator = part
        else:
            result.append((combinator, part))
            combinator = " "
    return result


def _split_list(selectors: str) -> list[str]:
    # Not the commas in parentheses
    return [item.strip() for item in re.split(r",(?![^()]*\))", selectors)]


def _match_pseudo(node: Node, name: str, args: str | None, state: str) -> bool:
    match name:
        case "not":
            return not any(match(node, item, state) for item in _split_list(args or ""))
        case "where":
            return any(match(node, item, state) for item in _split_list(args or ""))
        case "has":
            assert args and args.startswith("> ")
            return any(match(child, args[2:], state) for child in node.children)
        case "checked":
            return name in node.attrs
        case "hover" | "focus" | "focus-visible":
            return name in STATES.get(state, ())
    raise NotImplementedError(name)


def _match_compound(node: Node, compound: str, state: str) -> bool:
    for part in COMPOUND.finditer(compound):
        if (tag := part["tag"]) and tag not in ("*", node.tag):
            return False
        if part["cls"] and part["cls"] not in node.attrs.get("class", "").split():
            return False
        if part["attr"] and (
            part["attr"] not in node.attrs
            or part["value"] not in (None, node.attrs[part["attr"]])
        ):
            return False
        if part["element"] and node.tag != part["element"]:
            return False
        if part["pseudo"] and not _match_pseudo(
            node, part["pseudo"], part["args"], state
        ):
            return False
    return True


def match(node: Node, selector: str, state: str = "") -> bool:
    return _match_parts(node, _split_selector(selector), state)


def _match_parts(node: Node, parts: list[tuple[str, str]], state: str) -> bool:
    combinator, compound = parts[-1]
    # Styles of ::placeholder belong only to it, not to the element around it.
    if (node.tag == "::placeholder") != ("::" in compound):
        return False
    if not _match_compound(node, compound, state):
        return False
    if len(parts) == 1:
        return True
    if combinator == "+":
        return node.previous is not None and _match_parts(
            node.previous, parts[:-1], state
        )
    parent = node.parent
    while parent:
        if _match_parts(parent, parts[:-1], state):
            return True
        parent = parent.parent if combinator == " " else None
    return False


@cache
def get_specificity(selector: str) -> Specificity:
    a = b = c = 0
    for _, compound in _split_selector(selector):
        assert "".join(part[0] for part in COMPOUND.finditer(compound)) == compound
        for part in COMPOUND.finditer(compound):
            if part["pseudo"] in ("not", "has"):
                args = _split_list(part["args"].removeprefix("> "))
                x, y, z = max(map(get_specificity, args))
                a, b, c = a + x, b + y, c + z
            elif part["pseudo"] == "where" or part["tag"] == "*":
                continue
            elif part["tag"] or part["element"]:
                c += 1
            else:
                b += 1
    return a, b, c


def parse_color(value: str) -> RGB:
    if mix := re.fullmatch(r"color-mix\(in srgb, (\S+) (\d+)%, (\S+)\)", value):
        return blend(Color(mix[1]).rgb, Color(mix[3]).rgb, int(mix[2]) / 100)
    return Color(value).rgb


def blend(top: RGB, bottom: RGB, opacity: float) -> RGB:
    return tuple(
        x * opacity + y * (1 - opacity) for x, y in zip(top, bottom, strict=True)
    )


class Page:
    """The colors of the elements of a page in a state, such as ``hover``."""

    def __init__(self, root: Node, rules: list[Rule], state: str = "") -> None:
        self.root = root
        self.state = state
        self.used: set[str] = set()
        self.styles: dict[Node, dict[str, str]] = {}
        ordered = sorted(rules, key=lambda rule: get_specificity(rule[0]))
        for node in root.walk():
            style = self.styles[node] = {}
            for selector, declarations in ordered:
                if match(node, selector, state):
                    self.used.add(selector)
                    if "background" in declarations:
                        style.pop("background-color", None)
                        style.pop("background-image", None)
                    if "text-decoration" in declarations:
                        style.pop("text-decoration-thickness", None)
                    style.update(declarations)
            style.update(parse_declarations(node.attrs.get("style", "")))

    def _get(self, node: Node, name: str, default: str = "") -> Any:
        return self.styles[node].get(name, default)

    def color(self, node: Node) -> RGB:
        default = "#757575" if node.tag == "::placeholder" else "inherit"
        value = self._get(node, "color", default)
        if value == "inherit":
            return self.color(node.parent) if node.parent else (0, 0, 0)
        return parse_color(value)

    def background(self, node: Node | None) -> RGB:
        """Get what is behind the text of the element."""
        if node is None:
            return (255, 255, 255)
        # A mix of a color with a transparent one is on the page of the same color.
        value = HEX.search(self._get(node, "background-color"))
        color = Color(value[0]).rgb if value else self.background(node.parent)
        if match := re.search(
            r"rgb\(0 0 0 / (\d+)%", self._get(node, "background-image")
        ):
            color = blend((0, 0, 0), color, int(match[1]) / 100)
        return color

    def underline(self, node: Node) -> str:
        """Get the thickness of the underline of the element, or an empty text."""
        if self._get(node, "text-decoration") != "underline":
            return ""
        return str(self._get(node, "text-decoration-thickness", "auto"))

    def text(self, node: Node) -> RGB:
        """Get the color of the text, as it is seen on its background."""
        opacity, parent = 1.0, node
        while parent.parent:
            opacity *= float(self._get(parent, "opacity", "1"))
            parent = parent.parent
        return blend(self.color(node), self.background(node), opacity)
