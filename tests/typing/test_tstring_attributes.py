"""Attributes that accept t-strings must render them like the same plain text."""

import inspect
from importlib import import_module
from typing import Any, TypeVar, Unpack, get_args, get_origin, get_type_hints

import pytest

from ludic.attrs import AttrText, GlobalAttrs, GlobalAttrsOf, HyperlinkAttrs
from ludic.base import BaseElement
from ludic.catalog.headers import H1
from ludic.catalog.navigation import NavHeader
from ludic.catalog.pages import Body, Head
from ludic.catalog.tables import TableHead
from ludic.checks import _get_html_name, _get_known
from ludic.components import BaseComponent, Component
from ludic.contexts import get_language
from ludic.html import body, div, head
from ludic.types import AnyChildren
from ludic.utils import get_element_attrs_annotations

from .test_signatures import MODULES, typed_elements

VALUE = "7 '\"<&>"
CHILDREN: dict[str, tuple[Any, ...]] = {
    "html": (head(), body()),
    "HtmlPage": (Head(), Body()),
    "NavSection": (NavHeader("x"),),
    "Table": (TableHead("x"),),
    "TableOfContents": (H1("x"),),
    "WithIcon": ("x", "y"),
    "Switcher": (),
    "Tabs": (),
    "ChoiceField": (),
    "BarChart": ({"Mon": 1},),
    "Pairs": ({"x": "y"},),
    "Navigation": ({"x": "/"},),
}
REQUIRED: dict[str, Any] = {
    "to": "/",
    "page": 1,
    "pages": 3,
    "url": "/",
    "target": "x",
    "label": "x",
    "load_url": "/",
    "choices": [("a", "A")],
}


def _get_attrs(cls: type[BaseElement]) -> tuple[Any, dict[str, Any]]:
    annotation = inspect.signature(cls.__init__).parameters["attrs"].annotation
    assert get_origin(annotation) is Unpack
    (spec,) = get_args(annotation)
    return spec, get_type_hints(get_origin(spec) or spec)


def _accepts_tstring(hint: Any) -> bool:
    # The other type variable, ``N``, is for ``None``.
    return any(
        isinstance(arg, TypeVar) and arg.__name__ == "T"
        for arg in (hint, *get_args(hint))
    )


CLASSES = {
    f"svg.{cls.__name__}" if cls.__module__ == "ludic.svg" else cls.__name__: cls
    for cls, _, _ in typed_elements()
}


@pytest.mark.filterwarnings("ignore:The hrgroup element:DeprecationWarning")
@pytest.mark.parametrize("name", CLASSES)
def test_tstring_renders_like_text(name: str) -> None:
    cls: Any = CLASSES[name]
    spec, hints = _get_attrs(cls)
    children = CHILDREN.get(name, () if cls.void_element else ("x",))
    if name in ("Sidebar", "WithSidebar"):
        children = ("x", "y")
    required = {
        key: REQUIRED[key] for key in (get_origin(spec) or spec).__required_keys__
    }

    tested = 0
    for key, hint in hints.items():
        if not _accepts_tstring(hint):
            continue
        text, template = VALUE, t"{7} {VALUE.removeprefix('7 ')}"
        values: tuple[Any, Any] = (text, template)
        if key in ("dataset", "attrs"):
            values = ({"x": text}, {"x": template})
        expected, result = (
            cls(*children, **(required | {key: value})).to_html() for value in values
        )
        if not get_language(_get_html_name(key)):  # The values in code are literals
            assert result == expected, key
        assert "Template(" not in result, key
        tested += 1
    assert tested or not hints


@pytest.mark.filterwarnings("ignore:The hrgroup element:DeprecationWarning")
@pytest.mark.parametrize("name", CLASSES)
def test_global_attributes_are_not_lost(name: str) -> None:
    """A component must render the global attributes that its types accept."""
    cls: Any = CLASSES[name]
    spec, hints = _get_attrs(cls)
    children = CHILDREN.get(name, () if cls.void_element else ("x",))
    if name in ("Sidebar", "WithSidebar"):
        children = ("x", "y")
    required = {
        key: REQUIRED[key] for key in (get_origin(spec) or spec).__required_keys__
    }
    names = {*get_type_hints(GlobalAttrs)}
    if name == "Link":
        names |= get_type_hints(HyperlinkAttrs).keys()

    special = {"style": {"color": "kept"}, "classes": ["kept"]}
    special |= {"dataset": {"x": "kept"}, "attrs": {"x": "kept"}}
    for key in hints.keys() & names - required.keys():
        value = special.get(key, "kept")
        html = cls(*children, **required, **{key: value}).to_html()
        assert "kept" in html, key


COMPONENTS: dict[str, Any] = {
    cls.__qualname__: cls
    for module in MODULES
    if module.startswith("ludic.catalog.")
    for cls in vars(import_module(module)).values()
    if inspect.isclass(cls)
    and issubclass(cls, BaseComponent)
    and cls.__module__ == module
    and not inspect.isabstract(cls)
}


@pytest.mark.parametrize("name", COMPONENTS)
def test_components_take_the_attributes_of_their_element(name: str) -> None:
    cls = COMPONENTS[name]
    spec, hints = _get_attrs(cls)
    if name == "Head":
        # Its ``title`` is the one of the page, and nothing in it is shown, so there is
        # nothing to find by an id and nothing for htmx to replace.
        assert not hints.keys() & {"id", "hx_get"}
        return
    # The element ``html`` has no attributes of htmx in its types either
    assert hints.keys() >= ({"id"} if name == "HtmlPage" else {"id", "hx_get"})

    children = ("x", "y") if name in ("Sidebar", "WithSidebar") else ("x",)
    required = {
        key: REQUIRED[key] for key in (get_origin(spec) or spec).__required_keys__
    }
    html = cls(
        *CHILDREN.get(name, children), **required, id="my-id", hx_get="/my-url"
    ).to_html()
    assert html.count('id="my-id"') == 1
    assert 'hx-get="/my-url"' in html


def test_component_that_accepts_tstrings() -> None:
    class Box(Component[AnyChildren, GlobalAttrsOf[AttrText]]):
        def render(self) -> div:
            return div(*self.children, **self.attrs_for(div))

    assert Box("x", id=t"box-{1}").to_html() == '<div id="box-1">x</div>'
    known = get_element_attrs_annotations(Box).keys()
    assert known == get_type_hints(GlobalAttrs).keys()
    assert _get_known(Box) == known
