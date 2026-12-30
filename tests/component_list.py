"""The list of all components for coding agents, ``references/components.md``.

Without it, they read whole files of the catalog to find the arguments. The arguments
are from the code, only the words below are not. After a change in the catalog, run

    python -m tests.component_list
"""

import ast
import inspect
import json
import re
import sys
from annotationlib import Format, get_annotations
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, get_args, get_origin

from ludic import catalog
from ludic.catalog import layouts, shared
from ludic.styles.collect import from_components
from ludic.styles.themes import LightTheme

SKILL = Path(__file__).parent.parent / "skills" / "ludic"
PATH = SKILL / "references" / "components.md"

# What a component does, in the order of the list. Names with a comma are one line.
WORDS = {
    "## Pages": "",
    "HtmlPage": "the whole page. Search engines show the `description`",
    "Head, Body": "its parts, with the same arguments. More in the head: "
    '`HtmlPage(Head(script(src="/a.js"), title=title), content)`',
    "NavBar": "the bar at the top, with the name of the page and a `Navigation`",
    "Navigation": '`{"Home": "/"}` or items, `current=request.url` marks one',
    "NavItem, NavSection, NavHeader": "a menu in groups: "
    '`NavSection(NavHeader("Orders"), NavItem("New", to="/new"))`',
    "Pagination": "links to the pages of a list. `url=request.url` keeps the query",
    "TableOfContents": "links to the headings with an `id` in its children",
    "ColorSchemeToggle": "a button for the dark mode",
    "## Layouts": "",
    "Hero": (
        "the opening of a page. Its `h1` says what people get, not the name from the "
        "bar. `side` is next to it: a few facts, a picture or two or three fields"
    ),
    "Band": "a part with a background from edge to edge",
    "Box": "a gray box",
    "Card": "a box with a frame, a link with `to`",
    "Grid": "cards next to each other, at most `columns`",
    "Cluster": "a row that wraps",
    "Stack": "a column",
    "Switcher": "all next to each other, or all below each other",
    "WithSidebar": "two children, one is a `Sidebar(...)`",
    "Center": "as wide as a text",
    "Cover": "as high as the window, one card or form is in the middle",
    "Reel": "a row that scrolls to the side",
    "Frame": 'cuts a picture, `ratio="4/3"`',
    "## Contents": "",
    "List, NumberedList": "of texts or `Item`",
    "Item": "a row, with or without a picture: "
    '`Item(img(src="/a.jpg", alt=""), "Rye", note="Fresh", side="€5")`',
    "Table": "of dictionaries, or a `TableHead` and `TableRow`s. "
    '`sort={"Total": "total"}` with `url` makes links `?sort=total` and `-total`',
    "TableHead, TableRow": "the children are the cells",
    "Pairs": "labels and values from a dictionary",
    "Stat": "a large number",
    "BarChart": '`{"Jan": 40}`, or `{"Jan": {"2025": 40, "2026": 45}}` for years. '
    "Names with more than five characters make rows. "
    '`format="{:,} kWh"`, `kinds={"Jan": "danger"}`',
    "Badge": "a state",
    "Message": 'a notice, with `Title("Saved")` as its first child or without',
    "Quote": "what somebody said",
    "Tabs": '`{"First": content}` or `Tab(content, label="First")`',
    "LazyLoader": "gets its content after the page",
    "Loading": "moving dots",
    "Icon, WithIcon": '`WithIcon(Icon(src="/i.svg", alt=""), "Text")`',
    "CodeBlock": "a program in colors",
    "H1, H2, H3, H4": "headings, `anchor=True` adds a link to it",
    "WithAnchor, Anchor": "the same for another heading",
    "Paragraph, Link, Code, Key, Value": "`p`, `a` with `to`, `code`, `dt`, `dd`",
    "## Buttons and forms": "",
    "Button": "in a form, it sends the form",
    "ButtonLink": "a link that looks like a button",
    "ButtonPrimary, ButtonSecondary, ButtonInfo, ButtonSuccess, ButtonWarning, "
    "ButtonDanger, MessageInfo, MessageSuccess, MessageWarning, MessageDanger": (
        "the same as with `kind=`"
    ),
    "Form": "`refresh` has the ids that change when it is sent",
    "Fields": "makes the function `field`",
    "InputField, TextAreaField, SelectField, ChoiceField": "what `field` makes",
    "Option": 'in a list of `options`: `Option("Full", value="3", disabled=True)`. '
    "A dictionary in another is a group in a select, `Item` is a choice",
    "FormField, FieldMeta, create_fields": "a form from a class, see `forms.md`",
    "ColumnMeta, create_rows": "a table from a class, see `editable-tables.md`",
}
START = """\
# All components of the catalog

This list is complete, so do not read the source for a name or an argument. \
Write `c.Table` after `from ludic import catalog as c`.

- `...` are the children: elements, texts and lists of them. `None` is nothing.
- `name=` can be left out, `name` cannot. After it is the value that it has then, \
or its type, or nothing for a text. A `node` is one element or a text.
- Every component also takes the attributes of its HTML element: \
`id`, `class_`, `classes`, `style`, `hx_get`, `aria_label`.
"""
FIELD = """\
- `field(name, options=dict | list, type=, label=, error=, value=, checked=bool, ...)\
`: a label, a field and its error. \
`type` is one of `input`, or `textarea`, `checkbox`, and `radio` with `options`. \
`label=None` for none. Then what the element has: \
`rows`, `placeholder`, `autocomplete`, `required`, `maxlength`, `min`, `max`, `step`, \
`multiple`, `disabled`, `id`
"""
SHORT = {
    "AnyChildren": "node",
    "Anchor | bool": "bool",
    "_OrNone[GlobalAttrs, N]": "dict",
    "Mapping[str, object] | Iterable[tuple[str, PrimitiveChildren]] "
    "| ItemsView[str, object]": "dict",
    "SizeName | str": "Size",
    "Sequence[str]": "list",
    "str | Callable[[Any], str]": "",
    "Mapping[str, shared.Kind | None]": "dict",
    "Mapping[str, str]": "dict",
    "dict[str, Any]": "dict",
    "URLType": "",
    "object": "",
    "str": "",
    "T": "",
}


def get_type(annotation: str) -> str:
    """Write a type of the source in short, and nothing for a text."""
    text = re.sub(r"^(?:NotRequired|Required)\[(.*)\]$", r"\1", annotation)
    text = text.removeprefix("shared.")
    text = text.removesuffix(" | N").removesuffix(" | None")
    return SHORT.get(text, text)


def get_own(component: Any) -> dict[str, str]:
    """Get the arguments of a component that its HTML element does not have."""
    given = get_annotations(component.__init__, format=Format.STRING).get("attrs", "")
    match = re.match(r"Unpack\[(\w+)\[", given)
    module = sys.modules[component.__init__.__module__]
    return get_arguments(getattr(module, match[1])) if match else {}


def get_arguments(attrs: Any) -> dict[str, str]:
    """Get the types by the names, with ``=`` for what can be left out."""
    if not attrs.__module__.startswith("ludic.catalog"):
        return {}
    result: dict[str, str] = {}
    of_parents: set[str] = set()
    for base in attrs.__orig_bases__:
        parent = get_origin(base) or base
        result |= get_arguments(parent)
        of_parents |= {*getattr(parent, "__annotations__", ())}
    for name, annotation in get_annotations(attrs, format=Format.STRING).items():
        if name not in of_parents:
            is_needed = name in attrs.__required_keys__
            result[name] = "=" * (not is_needed) + get_type(annotation)
    return result


def read_defaults(component: Any) -> Iterator[tuple[str, object]]:
    """Read the values that the source of a component takes for an argument."""
    for node in ast.walk(ast.parse(inspect.getsource(component))):
        match node:
            # get(name, value)
            case ast.Call(
                func=ast.Attribute(attr="get"),
                args=[ast.Constant(str(name)), ast.Constant(value)],
            ):
                yield name, value
            # get(name) or value, get(name) in (None, value)
            case (
                ast.BoolOp(
                    op=ast.Or(),
                    values=[
                        ast.Call(args=[ast.Constant(str(name))]),
                        ast.Constant(value),
                    ],
                )
                | ast.Compare(
                    left=ast.Call(args=[ast.Constant(str(name))]),
                    comparators=[ast.Tuple([ast.Constant(None), ast.Constant(value)])],
                )
            ):
                yield name, value
            # if name is None: name = value
            case ast.If(
                test=ast.Compare(left=ast.Name(name), ops=[ast.Is()]),
                body=[ast.Assign(value=ast.Constant(value))],
            ):
                yield name, value


def get_defaults(component: Any, names: Iterable[str]) -> dict[str, str]:
    """Get the values that the code or the theme takes for these arguments."""
    parts = [catalog.Head, catalog.Body] if component is catalog.HtmlPage else []
    result = {k: v for part in [component, *parts] for k, v in read_defaults(part)}
    theme = LightTheme()
    sizes = {str(getattr(theme.sizes, x, "")): x for x in layouts._SIZES}
    rules = from_components(component, theme=theme) if parts == [] else {}
    for name in names:
        for owner in (theme, theme.code):
            if getattr(owner, name, None) is True:
                result[name] = True
        if layouts._SWITCHES.get(name, ("True",))[0] == "False":
            result[name] = True
        for selector, rule in rules.items():
            value = str(rule.get(layouts._get_name(name), ""))
            if value and not re.search(rf"\.{name}-|style|nowrap", str(selector)):
                result[name] = sizes.get(value, value)
                break
    # The default of a stack is a margin
    result |= {"gap": "xl"} if component is catalog.Stack else {}
    return {
        name: json.dumps(value) if isinstance(value, str) else str(value)
        for name, value in result.items()
        if name in names
        and value not in (None, False, "", "auto", "99")
        # Nobody asks for the long one of ``viewport``
        and len(str(value)) < 20
    }


def write_component(name: str) -> str:
    component = getattr(catalog, name)
    if not (inspect.isclass(component) and hasattr(component, "to_html")):
        signature = inspect.signature(component, annotation_format=Format.STRING)
        names = [
            key + "=" * (value.default is not value.empty)
            for key, value in signature.parameters.items()
        ]
        return f"{name}({', '.join(names)})"
    children = get_annotations(component.__init__, format=Format.STRING)["children"]
    parts = [] if children == "NoChildren" else ["..."]
    own = get_own(component)
    own |= {key: f"={x}" for key, x in get_defaults(component, own).items()}
    for key, type_ in sorted(own.items(), key=lambda item: item[1].startswith("=")):
        parts.append(
            key + (type_ if type_.startswith("=") else f": {type_}" * bool(type_))
        )
    return f"{name}({', '.join(parts)})"


def write_kinds() -> str:
    """Write what the types such as ``Kind`` can be."""
    types = {
        "c.Kind": shared.Kind,
        "ButtonKind": shared.ButtonKind,
        "ButtonSize": shared.ButtonSize,
        "Align": layouts.Align,
        "Justify": layouts.Justify,
        "Size` of `gap` and `padding": layouts.SizeName,
    }
    texts = [
        f"`{name}`: {' '.join(get_args(type_.__value__))}"
        for name, type_ in types.items()
    ]
    return f"- {'. '.join(texts)}, or as in CSS.\n"


def write_list() -> str:
    page, *parts = map(get_own, (catalog.HtmlPage, catalog.Head, catalog.Body))
    assert all(part.items() <= page.items() for part in parts)
    lines = [START, write_kinds()]
    for names, words in WORDS.items():
        if names.startswith("#"):
            lines.append(f"\n{names}\n\n")
            continue
        first, *others = names.split(", ")
        is_alone = first != "Head" and len(others) < 4
        shown = [write_component(first) if is_alone else first, *others]
        lines.append(f"- {', '.join(f'`{x}`' for x in shown)}: {words}\n")
        if first == "Fields":
            lines.append(FIELD)
    return "".join(lines)


if __name__ == "__main__":
    PATH.write_text(write_list(), "utf-8")
