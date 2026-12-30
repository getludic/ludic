import re
import sys
import threading
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from functools import cached_property, lru_cache
from string.templatelib import Template
from typing import Any, Final, Literal, Self, TypeIs, cast, overload, override

from ludic.base import BaseElement
from ludic.contexts import format_css_name, format_css_value
from ludic.format import escape_css, to_css_property

from .own_layouts import (
    OWN_LAYOUTS,
    AtRules,
    Layouts,
    find_fixed_tables,
    find_layouts,
    has_fixed_tables,
    has_layouts,
    let_found_tables_fit,
    take_space_of_elements_away,
)
from .selectors import (
    ONE_CLASS,
    Specificity,
    get_selector_of_class,
    get_selector_of_look,
    nest_selector,
    split_selectors,
    weaken_selector,
)
from .themes import Theme, get_default_theme, load_look
from .types import CSSProperties, GlobalStyles
from .variables import PREFIX, Variables, get_key, name_values, write_styles

# Without those that are also names of elements, which can be selectors in a rule
_PROPERTIES = CSSProperties.__annotations__.keys() - {
    *("cursor", "filter", "font", "marker", "mask")
}
# Old and new names that browsers know, but nobody needs as suggestions. If one of them
# has a dictionary from a visitor, it must not become a rule, see ``_check_selector``.
_OTHER_PROPERTIES: Final = re.compile(
    "app-region|buffered-rendering|color-(adjust|rendering)|flow-tolerance"
    "|glyph-orientation-(horizontal|vertical)|page-margin-safety"
    "|perspective-origin-[xy]|scroll-snap-margin(-(bottom|left|right|top))?|speak"
    "|supported-color-schemes|text-decoration-skip|transform-origin-[xyz]"
    "|((column|row)-)?rule(-(break|color|overlap|style|visibility-items|width"
    "|inset(-(cap|junction))?(-(end|start))?))?"
)

# At-rules whose content has nothing to do with the selectors around them.
_WITHOUT_SELECTORS = tuple(
    "@keyframes @-webkit-keyframes @font-face @page @property @counter-style "
    "@font-feature-values @font-palette-values @position-try".split()
)

# The styles of the last themes, whatever their names are. Apps can create themes in
# requests, one for every customer for example.
GLOBAL_STYLES_CACHE: list[_CacheEntry] = []
_MAX_THEMES = 64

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
    if name[:1] == "-" or name in _PROPERTIES or _OTHER_PROPERTIES.fullmatch(name):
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


class _Rules(CollectedStyles):
    """The rules for all themes whose styles differ only in the values."""

    @cached_property
    def css(self) -> str:
        return format_styles(self)


class CachedStyles(Mapping[Any, Any]):
    """Styles kept by ``from_loaded(cache=True)``, which are formatted only once.

    They have the values of a theme and the rules, which are shared by most themes.
    """

    def __init__(self, rules: Mapping[Any, Any], variables: Mapping[str, str]) -> None:
        self.rules = rules if isinstance(rules, _Rules) else _Rules(rules)
        self.variables = variables
        self._changes: tuple[CachedStyles, str | None] | None = None  # The last ones
        self._css: str | None = None

    @cached_property
    def _values(self) -> str:
        return format_styles(_get_root(self.variables))

    @property
    def css(self) -> str:
        if self._css:
            return self._css
        css = f"{self._values}\n{self.rules.css}"
        # Kept from the second time on, because a theme of one request is used only once
        self._css = "" if self._css is None else css
        return css

    @cached_property
    def version(self) -> str:
        """A hash of the styles."""
        import hashlib  # It loads OpenSSL, and only pages with linked styles need it

        return hashlib.sha256(self.css.encode()).hexdigest()[:16]

    def get_changes(self, base: CachedStyles) -> str | None:
        """Get the CSS that gives a page with the styles of the base these styles.

        If the rules differ in more than the values, all after the first different one
        are repeated, so that they have the same order as in complete styles. It is None
        if the base has a rule or a property which is not there.
        """
        # Only once, because another thread can replace it at any time
        if (last := self._changes) and last[0] is base:
            return last[1]
        changes = self._find_changes(base)
        self._changes = base, changes
        return changes

    def _find_changes(self, base: CachedStyles) -> str | None:
        # The value ``initial`` is the same as no variable
        everything = {**dict.fromkeys(base.variables, "initial"), **self.variables}
        values = {
            name: value
            for name, value in everything.items()
            if base.variables.get(name) != value
        }
        old, new = [*base.rules.items()], [*self.rules.items()]
        if self.rules is base.rules:
            start = len(new)
        else:
            pairs = enumerate(zip(old, new, strict=False))
            is_other = (i for i, (a, b) in pairs if not _is_same(a, b))
            start = next(is_other, min(len(old), len(new)))
            if not _has_all(dict(new[start:]), dict(old[start:])):
                return None
        return format_styles({**_get_root(values), **dict(new[start:])})

    def __getitem__(self, key: Any) -> Any:
        rules = self.rules if key in self.rules else _get_root(self.variables)
        return rules[key]

    def __iter__(self) -> Iterator[Any]:
        return iter((*_get_root(self.variables), *self.rules))

    def __len__(self) -> int:
        return sum(1 for _ in self)


def _get_root(variables: Mapping[str, str]) -> dict[Any, Any]:
    """Get the rule with the values of a theme.

    The key differs from the one of a rule for ``:root`` in the styles of a component.
    """
    values = {f"{PREFIX}{name}": value for name, value in variables.items()}
    return {(":root",): values} if values else {}


def _is_same(old: Any, new: Any) -> bool:
    """Check that two rules or their parts are the same, also in the order."""
    if isinstance(old, Mapping) and isinstance(new, Mapping):
        old, new = tuple(old.items()), tuple(new.items())
    if isinstance(old, tuple) and isinstance(new, tuple):
        return len(old) == len(new) and all(map(_is_same, old, new))
    return bool(old == new)


def _has_all(new: Mapping[Any, Any], old: Mapping[Any, Any]) -> bool:
    """Check that no rule or property is missing in the new styles."""
    return all(
        key in new and (not isinstance(value, Mapping) or _has_all(new[key], value))
        for key, value in old.items()
    )


class _CacheEntry:
    """The cached styles of a theme."""

    def __init__(self, theme: Theme, count: int) -> None:
        self.theme = theme
        self.count = count  # Of the loaded components
        self.name = theme.name
        self.key = get_key(theme)
        self.styles: CachedStyles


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

    Rules of an application come after those of Ludic, which are not stronger than
    one class.

    Plain elements in :class:`ludic.catalog.pages.HtmlPage` have no space between them
    where a component from outside of Ludic uses ``display: flex`` or ``grid``.
    """
    return _collect(components, theme or get_default_theme())


def collect_styles(
    components: Sequence[type[BaseElement]], theme: Theme
) -> CachedStyles:
    """Collect the styles with the values of the theme as CSS variables."""
    named, variables = name_values(theme)
    rules = _collect(components, theme, named, variables)
    # Most themes have the same names
    values = {sys.intern(name): text for name, text in variables.items()}
    return CachedStyles(rules, values)


def _collect(
    components: Sequence[type[BaseElement]],
    theme: Theme,
    named: Theme | None = None,
    variables: Variables | None = None,
) -> CollectedStyles:
    rules = _OrderedRules()
    collected: dict[int, Any] = {}  # The objects are kept, so no other gets their id

    def write(styles: Any) -> Mapping[Any, Any]:
        styles = _get_styles(styles, named or theme)
        return styles if variables is None else write_styles(styles, variables)

    with _THEME_LOCK:
        for component in components:
            styles = getattr(component, "styles", {})

            if not isinstance(styles, Mapping):
                continue

            # A component inherits the styles of its parent, which has the at-rules
            is_inherited = id(styles) in collected
            if not is_inherited:
                get_rules = _weaken if _is_from_catalog(component) else _get_rules
                collected[id(styles)] = styles, [*get_rules(write(styles))]
                _set_theme(styles, theme)
                _check(component, styles)

            for weight, key, value in collected[id(styles)][1]:
                if not (is_inherited and _is_at_rule(key)):
                    if key == _TABLE_LIST:  # The look is for cells next to each other
                        weight = (*_OF_THEME, 0, *_OF_APPLICATION, *weight)
                    rules.add(weight, key, value)

        _check(type(theme), _get_styles(theme.styles, theme))
        _check_theme(theme)
        for index, styles in enumerate(_get_theme_styles(named or theme)):
            rules.add_styles_of_theme(write(styles), index)

        all_styles = rules.sort()
        if OWN_LAYOUTS in all_styles:
            own = [*_get_own_styles(components, theme)]
            all_styles = _add_layouts(all_styles, own, theme, rules.at_rules)

    return all_styles


def _get_theme_styles(theme: Theme) -> tuple[Any, ...]:
    """Get the rules of the look and of the application, which win over it.

    Those of the light theme of the page go first, see ``Theme._with_styles_of``.
    """
    look = load_look(theme.look).get_styles if theme.look else {}
    return look, vars(theme).get("_light_styles", {}), theme.styles


def _check(owner: type, styles: Mapping[Any, Any]) -> None:
    from ludic import checks

    # The checks are on only during development
    if BaseElement._init_element is not checks._init_element:
        from ludic.style_checks import check_component

        check_component(owner, styles)


def _check_theme(theme: Theme) -> None:
    from ludic import checks

    if BaseElement._init_element is not checks._init_element:
        from ludic.style_checks import check_text

        check_text(theme)


class _OrderedRules:
    """The rules, which are sorted by the group that they belong to.

    What the application writes wins over a theme, and that over the catalog, whatever
    was imported first.

    A rule of the application with a selector of the catalog, such as ``.btn``, stays in
    its place, so ``.btn.primary`` and ``.btn:hover`` still win over it, as in 1.6. A
    theme or an at-rule can have the same selector once more, so what the application
    says is repeated there.
    """

    def __init__(self) -> None:
        self.rules: dict[Any, Any] = {}
        self.own: dict[Any, Any] = {}  # Those of the application with a selector
        self.weights: dict[Any, Specificity] = {}
        self.at_rules: Counter[str] = Counter()

    def add(
        self, weight: Specificity, key: Any, value: Any, is_new: bool = False
    ) -> None:
        """Add a rule to the one with the same selector, or after all if it is new."""
        if is_new or _is_at_rule(key):
            name = str(key)  # It can be a repeated one already
            number = self.at_rules[name] + (name in self.rules and is_new)
            self.at_rules[name] = number + 1
            key = _RepeatedAtRule(name, number) if number else name
        elif weight == _OF_APPLICATION:
            self.own[key] = _merge(self.own.get(key), value)
            value = {}
        self.weights[key] = min(self.weights.get(key, weight), weight)
        self.rules[key] = _merge(self.rules.get(key), value)

    def add_styles_of_theme(self, styles: Mapping[Any, Any], index: int) -> None:
        get = _get_rule_of_theme if index else _get_rule_of_look
        for weight, key, value in _weaken(styles, get=get):
            self.add((*_OF_THEME, index, *weight), key, value, is_new=True)

    def sort(self) -> CollectedStyles:
        for key, value in self.own.items():
            self.rules[key] = _merge(self.rules[key], value)
        items = sorted(self.rules.items(), key=lambda item: self.weights[item[0]])
        result = CollectedStyles(items)
        for key in result if self.own else ():
            if key not in self.own and self.weights[key] < _OF_APPLICATION:
                result[key] = self._repeat_own(str(key), result[key])
        return result

    def _repeat_own(self, key: str, rule: Any) -> Any:
        """Get the rule of a theme or an at-rule with what the application says."""
        if key.startswith("@"):
            if key.startswith(_WITHOUT_SELECTORS):
                return rule
            return {
                name: self._repeat_own(name, value)
                if isinstance(value, Mapping)
                else value
                for name, value in rule.items()
            }
        own = {
            name: value
            for name, value in self.own.get(key, {}).items()
            if not isinstance(value, Mapping) and _changes_any(name, rule)
        }
        # The order decides between ``border`` and ``border-color``
        others = {name: value for name, value in rule.items() if name not in own}
        return others | own if own else rule


@lru_cache
def _get_family(name: str) -> str:
    """Get a name that is the same, or starts the same, if two properties overlap.

    ``width`` is ``inline-size``, and a part of ``margin`` can be any other part of it.
    """
    name = str(to_css_property(name))
    if match := re.match(r"margin|padding|inset|(?:top|right|bottom|left)\Z", name):
        return name[: match.end()] if name[0] in "mp" else "inset"
    if name in ("border-collapse", "border-spacing"):
        return name.replace("-", "_")  # ``border`` does not set them
    if name.startswith("border"):
        return "radius" if name.endswith("radius") else "border"
    if name in ("row-gap", "column-gap"):
        return "gap"
    name = name.replace("line-height", "font-line")  # ``font`` sets it too
    return name.replace("width", "inline-size").replace("height", "block-size")


def _changes_any(name: Any, rule: Mapping[Any, Any]) -> bool:
    """Check if a rule sets the property or a part of it, as ``border`` does."""
    family = _get_family(str(name))
    return any(
        f"{family}-".startswith(f"{other}-") or f"{other}-".startswith(f"{family}-")
        for other in map(_get_family, map(str, rule))
    )


def _is_from_catalog(component: type[BaseElement]) -> bool:
    """Check if the component has the styles of a class from Ludic."""
    owner = next((cls for cls in component.__mro__ if "styles" in vars(cls)), None)
    return owner is not None and owner.__module__.startswith("ludic.")


def _set_theme(styles: Any, theme: Theme) -> None:
    if (context := getattr(styles, "context", None)) is not None:
        context["theme"] = theme


def _get_styles(styles: Any, theme: Theme) -> Mapping[Any, Any]:
    """Get the rules of a ``style`` element or a function, or the dictionary itself."""
    if callable(styles):
        return cast(Mapping[Any, Any], styles(theme))
    _set_theme(styles, theme)
    # Only once, because every access to the element calls its function again
    return cast(Mapping[Any, Any], getattr(styles, "styles", styles))


def _get_own_styles(
    components: Sequence[type[BaseElement]], theme: Theme
) -> Iterator[Mapping[Any, Any]]:
    """Get the styles of an application, and those of its theme."""
    for styles in _get_theme_styles(theme):
        yield _get_styles(styles, theme)
    for component in components:
        if not _is_from_catalog(component):
            styles = _get_styles(getattr(component, "styles", None), theme)
            if isinstance(styles, Mapping):
                yield styles


def _find_in(
    own: Sequence[Mapping[Any, Any]],
    has: Callable[[Mapping[Any, Any]], bool],
    find: Callable[[str], Layouts],
) -> dict[AtRules, dict[str, None]]:
    """Find the selectors of some elements in the styles of an application."""
    found: dict[AtRules, dict[str, None]] = {}
    for styles in own:
        if has(styles):
            css = format_styles(cast(GlobalStyles, styles))
            for names, selectors in find(css).items():
                found.setdefault(names, {}).update(dict.fromkeys(selectors))
    return found


def _repeat(name: str, at_rules: Counter[str]) -> str:
    """Get a key for another at-rule with the same text."""
    number = at_rules[name]
    at_rules[name] += 1
    return _RepeatedAtRule(name, number) if number else name


def _add_layouts(
    styles: CollectedStyles,
    own: Sequence[Mapping[Any, Any]],
    theme: Theme,
    at_rules: Counter[str],
) -> CollectedStyles:
    """Add the containers and the tables that an application lays out by itself."""
    if layouts := _find_in(own, has_layouts, find_layouts):
        styles = _add_containers(styles, layouts, at_rules)
    # In 1.6, no table was wider than its place
    if theme.look != "1.6":
        tables = _find_in(own, has_fixed_tables, find_fixed_tables)
        for name, rule in let_found_tables_fit(tables):
            styles[_repeat(name, at_rules)] = rule
    return styles


def _add_containers(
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
            result[_repeat(name, at_rules) if _is_at_rule(name) else name] = rule
    return result


def _is_at_rule(key: str | tuple[str, ...]) -> TypeIs[str]:
    return isinstance(key, str) and key.startswith("@")


_OF_THEME: Final[Specificity] = (8,)
_OF_APPLICATION: Final[Specificity] = (9,)
_TABLE_LIST: Final = "@container ludic-table (width < 30rem)"


def _get_rule_of_theme(selector: str) -> tuple[Specificity, str]:
    """Get the selector, and the place that the rule has in CSS among others."""
    weight, _ = weaken_selector(selector)
    return (*_OF_THEME, *weight), get_selector_of_class(selector)


def _get_rule_of_look(selector: str) -> tuple[Specificity, str]:
    weight, _ = _get_rule_of_theme(selector)
    return weight, get_selector_of_look(selector)


def _split_key(key: Any) -> Iterator[str]:
    """Get the single selectors, each of which has its own specificity."""
    for text in key if isinstance(key, tuple) else (key,):
        text = str(format_css_name(text) if isinstance(text, Template) else text)
        yield from (text,) if _is_at_rule(text) else split_selectors(text)


def _weaken(
    styles: Mapping[Any, Any],
    parents: Sequence[str] = (),
    get: Callable[[str], tuple[Specificity, str]] = weaken_selector,
) -> Iterator[tuple[Specificity, str, Mapping[Any, Any]]]:
    """Get the rules of the catalog with the specificity of one class at most.

    So one class of an application wins over them. In the catalog, the rules have the
    order of the specificity that they had, so the same ones win as before.
    """
    declarations = {k: v for k, v in styles.items() if not isinstance(v, Mapping)}
    for parent in parents if declarations else ():
        weight, selector = get(parent)
        yield max(weight, ONE_CLASS), selector, declarations

    for key, value in styles.items():
        if not isinstance(value, Mapping):
            continue
        selectors: list[str] = []
        for name in _split_key(key):
            if name.startswith(_WITHOUT_SELECTORS):
                yield ONE_CLASS, name, value
            elif name.startswith("@"):
                blocks: dict[Specificity, dict[str, Any]] = {}
                for weight, selector, rule in _weaken(value, parents, get):
                    block = blocks.setdefault(weight, {})
                    block[selector] = _merge(block.get(selector), rule)
                yield from ((weight, name, block) for weight, block in blocks.items())
            elif parents:
                _check_selector(key)
                selectors.extend(nest_selector(parent, name) for parent in parents)
            else:
                selectors.append(name)
        if selectors:
            yield from _weaken(value, selectors, get)


def _get_rules(
    styles: Mapping[Any, Any],
) -> Iterator[tuple[Specificity, str | tuple[str, ...], Mapping[Any, Any]]]:
    """Get the blocks of the styles, and every at-rule with a key of its own."""
    for key, value in styles.items():
        if not isinstance(value, Mapping):
            continue
        if isinstance(key, tuple) and any(map(_is_at_rule, key)):
            for name in key:
                yield _OF_APPLICATION, name, value
        else:
            yield _OF_APPLICATION, key, value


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
    """Get all components imported so far, and those used as ``c.Table`` later."""
    from ludic.components import COMPONENT_REGISTRY

    # Without it, a page would have the styles of the catalog and not use them
    if "ludic.catalog" in sys.modules:
        from ludic.catalog.utils import load_used_components

        load_used_components()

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
        styles = collect_styles(loaded, theme)
        return cast(GlobalStyles, CollectedStyles(styles.items()))

    # Most themes are created once, and this is much faster than comparing the values
    for entry in GLOBAL_STYLES_CACHE:
        if entry.theme is theme and entry.count == len(loaded):
            return entry.styles
    entries = [entry for entry in GLOBAL_STYLES_CACHE if entry.count == len(loaded)]
    # Before the styles are made, because they can fill cached properties
    new = _CacheEntry(theme, len(loaded))
    for entry in entries:
        if entry.name == new.name and entry.key == new.key:
            entry.theme = theme
            return entry.styles

    new.styles = collect_styles(loaded, theme)
    # Most themes have the same rules. The last ones are enough: with a rule of its own
    # in every theme, a comparison with all of them would take 60 ms for every page.
    known = {id(entry.styles.rules): entry.styles.rules for entry in entries}
    for rules in [*known.values()][-2:]:
        if _is_same(rules, new.styles.rules):
            new.styles.rules = rules
            break
    GLOBAL_STYLES_CACHE[:] = [*entries, new][-_MAX_THEMES:]
    return new.styles
