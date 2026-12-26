import hashlib
import threading
from collections.abc import Mapping, MutableMapping
from functools import cached_property
from string.templatelib import Template
from typing import Any, Literal, overload

from ludic.base import BaseElement
from ludic.format import format_css_template

from .themes import Theme, get_default_theme
from .types import GlobalStyles

# The number of loaded components and their styles per theme name.
GLOBAL_STYLES_CACHE: MutableMapping[str, tuple[int, CachedStyles]] = {}

# The styles read the theme from their context, which all threads share.
_THEME_LOCK = threading.RLock()


def format_styles(styles: GlobalStyles, separator: str = "\n") -> str:
    """Format styles from all registered elements.

    Args:
        styles (GlobalStyles): Styles to format.
    """
    result: list[str] = []
    nodes_to_parse: list[
        tuple[list[str], str | Mapping[str | tuple[str, ...], Any]]
    ] = [([], styles)]

    while nodes_to_parse:
        parents, node = nodes_to_parse.pop(0)

        content = []
        if isinstance(node, str):
            content.append(node)
        else:
            for key, value in node.items():
                if isinstance(value, Template):
                    value = format_css_template(value)
                if isinstance(value, str | int | float):
                    content.append(f"{key}: {value};")
                elif isinstance(value, Mapping):
                    keys = (key,) if isinstance(key, str | int | float) else key
                    for key in keys:
                        nodes_to_parse.append(
                            (
                                [*parents, key],
                                format_styles(value, separator=" ")
                                if key.startswith("@")
                                else value,
                            )
                        )

        if content:
            result.append(f"{' '.join(parents)} {{ {' '.join(content)} }}")

    return separator.join(result)


class CachedStyles(dict[str | tuple[str, ...], Any]):
    """Styles kept by ``from_loaded(cache=True)``, which are formatted only once.

    Pages share them, so they must not be changed.
    """

    @cached_property
    def css(self) -> str:
        return format_styles(self)

    @cached_property
    def version(self) -> str:
        """A hash of the styles."""
        return hashlib.sha256(self.css.encode()).hexdigest()[:16]


def from_components(
    *components: type[BaseElement], theme: Theme | None = None
) -> GlobalStyles:
    """Global styles collector from given components.

    Example usage:

        class Page(Component[AnyChildren, NoAttrs]):

            @override
            def render(self) -> html:
                return html(
                    head(
                        title("An example Example"),
                        styles(collect_from_components()),
                    ),
                    body(
                        *self.children,
                    ),
                )

    This would render an HTML page containing the ``<style>`` element
    with the styles the given components.

    When two components use the same selector or at-rule, e.g. the same
    ``@media`` query, their declarations are merged. A property declared by
    both takes the value of the later component, as it would in the cascade.
    """
    theme = theme or get_default_theme()
    all_styles: dict[str | tuple[str, ...], Any] = {}

    with _THEME_LOCK:
        for component in components:
            styles = getattr(component, "styles", {})

            if not isinstance(styles, Mapping):
                continue
            elif (context := getattr(styles, "context", None)) is not None:
                context["theme"] = theme

            for key, value in styles.items():
                if isinstance(value, Mapping):
                    all_styles[key] = _merge(all_styles.get(key), value)

    return all_styles


def _merge(current: Any, new: Mapping[Any, Any]) -> dict[Any, Any]:
    """Merge the declarations or nested rules of two style blocks."""
    merged = dict(current) if isinstance(current, Mapping) else {}
    for key, value in new.items():
        if isinstance(value, Mapping):
            merged[key] = _merge(merged.get(key), value)
        else:
            merged[key] = value
    return merged


def get_loaded_components() -> list[type[BaseElement]]:
    """Get all components imported so far."""
    from ludic.components import COMPONENT_REGISTRY

    return [cls for classes in list(COMPONENT_REGISTRY.values()) for cls in classes]


@overload
def from_loaded(cache: Literal[True], theme: Theme | None = None) -> CachedStyles: ...
@overload
def from_loaded(cache: bool = False, theme: Theme | None = None) -> GlobalStyles: ...
def from_loaded(cache: bool = False, theme: Theme | None = None) -> GlobalStyles:
    """Global styles collector from loaded components.

    Args:
        cache (bool): Whether to cache the result until more components are loaded.
            Default is False. The cached styles are shared and formatted only once,
            so do not change them.

    Returns:
        GlobalStyles: Collected styles from loaded components.
    """
    theme = theme or get_default_theme()
    loaded = get_loaded_components()
    if not cache:
        return from_components(*loaded, theme=theme)

    cached = GLOBAL_STYLES_CACHE.get(theme.name)
    if cached is None or cached[0] != len(loaded):
        styles = CachedStyles(from_components(*loaded, theme=theme))
        cached = GLOBAL_STYLES_CACHE[theme.name] = (len(loaded), styles)
    return cached[1]
