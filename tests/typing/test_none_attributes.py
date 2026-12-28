"""``None`` must mean the same as an attribute that is not given."""

import warnings
from collections.abc import Callable
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, get_origin

import pytest

from ludic.catalog import (
    buttons,
    forms,
    headers,
    items,
    loaders,
    navigation,
    pages,
    quotes,
    tables,
    typography,
)
from ludic.compiler import compiled
from ludic.html import a, div, h2
from ludic.html import input as html_input

from .test_tstring_attributes import CHILDREN, CLASSES, REQUIRED, _get_attrs

# ``None`` leaves out what these add, see the docstring of ``Head``.
KEPT = {("Head", key) for key in ("title", "charset", "load_styles", "htmx_config")}


class Tags(HTMLParser):
    """The tags and texts. The order of attributes means nothing."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.found: list[Any] = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.found.append((tag, sorted(attrs, key=str)))

    def handle_endtag(self, tag: str) -> None:
        self.found.append(tag)

    def handle_data(self, data: str) -> None:
        self.found.append(data)


@pytest.mark.filterwarnings("ignore:The hrgroup element:DeprecationWarning")
@pytest.mark.parametrize("name", CLASSES)
def test_none_is_like_a_missing_attribute(name: str) -> None:
    cls: Any = CLASSES[name]
    spec, hints = _get_attrs(cls)
    origin = get_origin(spec) or spec
    children = CHILDREN.get(name, () if cls.void_element else ("x",))
    if name in ("Sidebar", "WithSidebar"):
        children = ("x", "y")
    required = {key: REQUIRED[key] for key in origin.__required_keys__}

    expected = cls(*children, **required).to_html()
    for key in hints.keys() - required.keys():
        if (name, key) not in KEPT:
            html = cls(*children, **required, **{key: None}).to_html()
            assert Tags(html).found == Tags(expected).found, key


@pytest.mark.parametrize(
    ("create", "expected"),
    [
        (
            lambda none: navigation.NavItem("x", to="/", active=True, classes=none),
            navigation.NavItem("x", to="/", active=True),
        ),
        (
            lambda none: forms.InputField(name="x", id=none, error="No", label="X"),
            forms.InputField(name="x", error="No", label="X"),
        ),
        (
            lambda none: forms.Form(html_input(type="file"), enctype=none),
            forms.Form(html_input(type="file")),
        ),
        (
            lambda none: quotes.Quote("x", source_url="/", source_text=none),
            quotes.Quote("x", source_url="/"),
        ),
        (
            lambda none: typography.CodeBlock(" x", line_numbers=none, language="py"),
            typography.CodeBlock(" x", language="py"),
        ),
        (
            lambda none: headers.WithAnchor(h2("A b", id=none)),
            headers.WithAnchor(h2("A b")),
        ),
        (
            lambda none: pages.Body(htmx_enabled=none, htmx_version="4"),
            pages.Body(htmx_version="4"),
        ),
        (
            lambda none: pages.Body(htmx_enabled=True, htmx_version=none),
            pages.Body(htmx_enabled=True),
        ),
        (
            lambda none: buttons.ButtonLink("x", to=none),
            buttons.ButtonLink("x", to="#"),
        ),
        (
            lambda none: loaders.LazyLoader(load_url="/", placeholder=none),
            loaders.LazyLoader(load_url="/"),
        ),
        (
            lambda none: tables.Table(tables.TableHead("x"), body_attrs=none),
            tables.Table(tables.TableHead("x")),
        ),
        (lambda none: items.Pairs(items=none), items.Pairs()),
    ],
)
def test_none_with_other_attributes(
    create: Callable[[Any], Any], expected: Any
) -> None:
    assert Tags(create(None).to_html()).found == Tags(expected.to_html()).found


SOURCE = """
from ludic.catalog.typography import Link
from ludic.html import a, div

def constant():
    return div(a("x", href=None, class_=None), id=None, hidden=None)

def value(x):
    return div(a("x", href=x, classes=["a", x]), id=x, hidden=x, hx_get=x, style=x)

def component(x):
    return div(Link("x", to="/", classes=x, aria_current=x), title=x)
"""


def test_none_in_compiled_functions(tmp_path: Path) -> None:
    path = tmp_path / "source.py"
    path.write_text(SOURCE)
    scope: dict[str, Any] = {"__name__": "source"}
    exec(compile(SOURCE, str(path), "exec"), scope)  # noqa: S102
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        constant, value, component = (
            compiled(scope[name]) for name in ("constant", "value", "component")
        )
    for _ in range(3):
        assert constant().to_html() == "<div><a>x</a></div>"
        assert value(None).to_html() == '<div><a class="a">x</a></div>'
        assert component(None).to_html() == '<div><a href="/">x</a></div>'
        for x in ("", False, "b"):
            assert value(x).to_html() == scope["value"](x).to_html()


def test_wrong_classes_are_still_an_error() -> None:
    wrong: Any = 0
    with pytest.raises(TypeError, match="not int"):
        typography.Code("x", classes=wrong).to_html()


def test_example_from_the_readme() -> None:
    def link(active: bool) -> str:
        return a("Home", href="/", aria_current="page" if active else None).to_html()

    assert link(True) == '<a href="/" aria-current="page">Home</a>'
    assert link(False) == '<a href="/">Home</a>'
    assert div(id=None).to_html() == "<div></div>"
