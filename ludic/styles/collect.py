import hashlib
import threading
from collections import Counter
from collections.abc import Iterator, Mapping, MutableMapping, Sequence
from dataclasses import fields, is_dataclass
from functools import cached_property, lru_cache
from inspect import ismemberdescriptor
from string.templatelib import Template
from typing import Any, Literal, NamedTuple, Self, TypeIs, cast, overload, override

from ludic.base import BaseElement
from ludic.contexts import format_css_name, format_css_value
from ludic.format import escape_css, to_css_property

from .own_layouts import (
    OWN_LAYOUTS,
    AtRules,
    find_layouts,
    has_layouts,
    take_space_of_elements_away,
)
from .selectors import nest_selector
from .themes import Theme, get_default_theme
from .types import CSSProperties, GlobalStyles

# Without those that are also names of elements, which can be selectors in a rule
_PROPERTIES = CSSProperties.__annotations__.keys() - {
    *("cursor", "filter", "font", "marker", "mask")
}

# At-rules whose content has nothing to do with the selectors around them.
_WITHOUT_SELECTORS = tuple(
    "@keyframes @-webkit-keyframes @font-face @page @property @counter-style "
    "@font-feature-values @font-palette-values @position-try".split()
)

# The number of loaded components and their styles per theme name. Themes with the same
# name can have other values, so there can be more styles for one name.
GLOBAL_STYLES_CACHE: MutableMapping[str, tuple[int, tuple[_CacheEntry, ...]]] = {}

# The most themes with the same name to keep, because apps can create them in requests.
_MAX_THEMES_PER_NAME = 64

# The styles read the theme from their context, which all threads share.
_THEME_LOCK = threading.RLock()


def format_styles(styles: GlobalStyles, separator: str = "\n") -> str:
    """Format styles from all registered elements.

    The rules have the order of the source, as with nesting in CSS: a rule comes first,
    then the rules nested in it, and then the next rule. See ``GlobalStyles`` for the
    selectors of nested rules.

    Args:
        styles (GlobalStyles): Styles to format.
        separator (str): The text between two rules.
    """
    rules: list[str] = []
    _write_rules(styles, [], rules)
    return escape_css(separator.join(rules))


def _write_rules(
    styles: Mapping[Any, Any], parents: Sequence[str], rules: list[str]
) -> None:
    """Write the declarations for the parent selectors and then the nested rules.

    A parent can be a list of selectors such as ``h2, h3``, which is one rule.
    """
    declarations, nested = _split_rule(styles, is_in_rule=bool(parents))
    if declarations:
        if parents:
            rules.extend(f"{parent} {{ {declarations} }}" for parent in parents)
        else:  # Inside of an at-rule without selectors, such as ``@font-face``
            rules.append(declarations)

    for key, value in nested:
        selectors: list[str] = []
        keys = (key,) if isinstance(key, str | Template) else key
        for name in map(format_css_name, keys):
            if name.startswith("@"):
                # The selectors around an at-rule belong inside of it
                inside = () if name.startswith(_WITHOUT_SELECTORS) else parents
                content: list[str] = []
                _write_rules(value, inside, content)
                rules.append(f"{name} {{ {' '.join(content)} }}")
            elif parents:
                selectors.extend(_join(parent, name) for parent in parents)
            else:
                selectors.append(name)
        if selectors:
            _write_rules(value, selectors, rules)


def _join(parent: str, selector: str) -> str:
    """Get the nested selector, which has to be only a selector again.

    Both parts are, but ``/`` and ``*`` together start a comment. A part that was not
    one before is code of the developer, who marked it as ``Safe``, so it stays.
    """
    joined = nest_selector(parent, selector)
    if (formatted := format_css_name(joined)) != joined:
        if all(format_css_name(str(part)) == part for part in (parent, selector)):
            return str(formatted)
    return joined


def _check_selector(key: Any) -> None:
    """Check that the key of a dictionary inside of a rule is not a property.

    The value can come from data, and its keys must not become selectors.
    """
    if not isinstance(key, str | Template):
        return
    name = to_css_property(str(format_css_name(key)).strip()).lower()
    if name.startswith("-") or name in _PROPERTIES:
        raise TypeError(
            f"{name!r} is a property of CSS, so its value cannot be a dictionary. "
            f"Write a text or a number. If it is the name of an element, "
            f"write '& {name}'."
        )


def _split_rule(
    styles: Mapping[Any, Any], is_in_rule: bool
) -> tuple[str, list[tuple[Any, Mapping[Any, Any]]]]:
    """Get the formatted declarations and the nested rules."""
    declarations: list[str] = []
    nested: list[tuple[Any, Mapping[Any, Any]]] = []
    for key, value in styles.items():
        if isinstance(value, str | int | float | Template):
            name = format_css_name(to_css_property(key))
            declarations.append(f"{name}: {format_css_value(name, value)};")
        elif isinstance(value, Mapping):
            if is_in_rule:
                _check_selector(key)
            nested.append((key, value))
    return " ".join(declarations), nested


class CollectedStyles(dict[str | tuple[str, ...], Any]):
    """Styles from components, which ``ludic.style_checks`` checks for each of them."""


class CachedStyles(CollectedStyles):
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


class _Snapshot(NamedTuple):
    """The values of a theme or of its part, which do not change with the theme."""

    cls: type
    names: list[Any]
    values: list[Any]
    is_in_dict: bool
    """Whether ``__dict__`` has all the values, which is faster to read."""


class _CacheEntry:
    """The cached styles of a theme."""

    def __init__(self, theme: Theme, snapshot: _Snapshot, styles: CachedStyles) -> None:
        self.theme = theme
        self.snapshot = snapshot
        self.styles = styles


@lru_cache
def _get_slots(cls: type) -> tuple[str, ...] | None:
    """Get the fields that a dataclass keeps outside of ``__dict__`` of its objects.

    It is None for other classes.
    """
    if not is_dataclass(cls):
        return None
    names = (field.name for field in fields(cls))
    return tuple(name for name in names if ismemberdescriptor(getattr(cls, name, None)))


def _get_parts(value: Any) -> Mapping[Any, Any] | None:
    """Get the values inside of a dataclass or a collection, None for other types."""
    cls: Any = type(value)
    if (slots := _get_slots(cls)) is not None:
        parts: dict[str, Any] = getattr(value, "__dict__", {})
        if slots:
            return parts | {name: getattr(value, name, None) for name in slots}
        return parts
    if cls is dict:
        return cast(dict[Any, Any], value)
    if cls is list or cls is tuple:
        return dict(enumerate(value))
    return None


def _take_snapshot(value: Any) -> Any:
    if (parts := _get_parts(value)) is None:
        return value
    return _Snapshot(
        cls=type(value),
        names=[*parts],
        values=[*map(_take_snapshot, parts.values())],
        is_in_dict=parts is getattr(value, "__dict__", None),
    )


def _is_same(value: Any, snapshot: Any) -> bool:
    """Check that a theme or its part has the same values as the snapshot.

    The operator ``==`` is not enough: themes can be equal when only their names are,
    and a ``ColorRange`` is equal to another one with different variants.
    """
    if type(snapshot) is _Snapshot:
        cls, names, values, is_in_dict = snapshot
        if type(value) is not cls:
            return False
        parts = value.__dict__ if is_in_dict else _get_parts(value)
        if parts is None or [*parts] != names:
            return False
        for part, expected in zip(parts.values(), values):  # noqa: B905
            # Themes share most of the default values, so this is the usual case
            if part is not expected and not _is_same(part, expected):
                return False
        return True
    return value is snapshot or (
        type(value) is type(snapshot)
        and bool(value == snapshot)
        and getattr(value, "__dict__", None) == getattr(snapshot, "__dict__", None)
    )


def _find_entry(entries: tuple[_CacheEntry, ...], theme: Theme) -> _CacheEntry | None:
    # Most themes are created once, and this is much faster than comparing the values
    for entry in entries:
        if entry.theme is theme:
            return entry
    for entry in entries:
        if _is_same(theme, entry.snapshot):
            entry.theme = theme
            return entry
    return None


class _RepeatedAtRule(str):
    """An at-rule that an earlier component has too.

    It has the same text, but a dictionary keeps both because of the number. The first
    one is a normal text, so ``styles["@media print"]`` finds it.
    """

    number: int

    def __new__(cls, text: str, number: int = 1) -> Self:
        self = super().__new__(cls, text)
        self.number = number
        return self

    @override
    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, _RepeatedAtRule)
            and str(self) == str(other)
            and self.number == other.number
        )

    @override
    def __ne__(self, other: object) -> bool:  # The one of ``str`` compares the text
        return not self == other

    @override
    def __hash__(self) -> int:
        return hash((str(self), self.number))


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

    When two components use the same selector, their declarations are merged.
    A property declared by both takes the value of the later component, as it
    would in the cascade. At-rules such as ``@media`` stay after the styles of
    their own component, so they are repeated if more components have them.

    Plain elements in :class:`ludic.catalog.pages.HtmlPage` have no space between them
    where a component from outside of Ludic uses ``display: flex`` or ``grid``.
    """
    theme = theme or get_default_theme()
    all_styles = CollectedStyles()
    at_rules: Counter[str] = Counter()
    collected: dict[int, Any] = {}  # The objects are kept, so no other gets their id

    # They are on only during development, see ``ludic.checks``.
    from ludic import checks

    has_checks = BaseElement._init_element is not checks._init_element

    with _THEME_LOCK:
        for component in components:
            styles = getattr(component, "styles", {})

            if not isinstance(styles, Mapping):
                continue
            elif (context := getattr(styles, "context", None)) is not None:
                context["theme"] = theme

            # A component inherits the styles of its parent, which has the at-rules
            is_inherited = id(styles) in collected
            collected[id(styles)] = styles
            if has_checks and not is_inherited:
                from ludic.style_checks import check_component

                check_component(component, styles)

            for key, value in _get_rules(styles):
                if not _is_at_rule(key):
                    all_styles[key] = _merge(all_styles.get(key), value)
                elif not is_inherited:
                    name = str(key)  # It can be a repeated one already
                    number = at_rules[name]
                    at_rules[name] += 1
                    all_styles[_RepeatedAtRule(name, number) if number else name] = (
                        _merge(None, value)
                    )

        if OWN_LAYOUTS in all_styles and (layouts := _find_own_layouts(components)):
            all_styles = _add_layouts(all_styles, layouts, at_rules)

    return all_styles


def _find_own_layouts(
    components: Sequence[type[BaseElement]],
) -> dict[AtRules, dict[str, None]]:
    """Find the containers with flex or grid in the styles of an application."""
    found: dict[AtRules, dict[str, None]] = {}
    for component in components:
        owner = next((cls for cls in component.__mro__ if "styles" in vars(cls)), None)
        if owner is None or owner.__module__.startswith("ludic."):
            continue
        styles: Any = getattr(component, "styles", None)
        if isinstance(styles, Mapping) and has_layouts(styles):
            css = format_styles(cast(GlobalStyles, styles))
            for names, selectors in find_layouts(css).items():
                found.setdefault(names, {}).update(dict.fromkeys(selectors))
    return found


def _add_layouts(
    styles: CollectedStyles,
    layouts: dict[AtRules, dict[str, None]],
    at_rules: Counter[str],
) -> CollectedStyles:
    """Add the containers of an application to the rule without space.

    The rule stays in its place, so all other rules without specificity that come after
    it still win.
    """
    result = CollectedStyles()
    for key, value in styles.items():
        if key != OWN_LAYOUTS:
            result[key] = value
            continue
        for name, rule in take_space_of_elements_away(layouts).items():
            if _is_at_rule(name):
                number = at_rules[name]
                at_rules[name] += 1
                name = _RepeatedAtRule(name, number) if number else name
            result[name] = rule
    return result


def _is_at_rule(key: str | tuple[str, ...]) -> TypeIs[str]:
    return isinstance(key, str) and key.startswith("@")


def _get_rules(
    styles: GlobalStyles,
) -> Iterator[tuple[str | tuple[str, ...], Mapping[Any, Any]]]:
    """Get the blocks of the styles, and every at-rule with a key of its own."""
    for key, value in styles.items():
        if not isinstance(value, Mapping):
            continue
        if isinstance(key, tuple) and any(map(_is_at_rule, key)):
            for name in key:
                yield name, value
        else:
            yield key, value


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
            so do not change them. Themes with other values have their own styles, but
            a theme changed after its styles were cached keeps them. Change a copy.
        theme (Theme): The theme of the styles, the default theme if None.

    Returns:
        GlobalStyles: Collected styles from loaded components.
    """
    theme = theme or get_default_theme()
    loaded = get_loaded_components()
    if not cache:
        return from_components(*loaded, theme=theme)

    count, entries = GLOBAL_STYLES_CACHE.get(theme.name, (0, ()))
    if count != len(loaded):
        entries = ()
    if (entry := _find_entry(entries, theme)) is None:
        # Before the styles are made, because they can fill cached properties
        snapshot = _take_snapshot(theme)
        styles = CachedStyles(from_components(*loaded, theme=theme))
        entry = _CacheEntry(theme, snapshot, styles)
        entries = (*entries, entry)[-_MAX_THEMES_PER_NAME:]
        GLOBAL_STYLES_CACHE[theme.name] = (len(loaded), entries)
    return entry.styles
