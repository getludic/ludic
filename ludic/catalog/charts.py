from collections.abc import Callable, Iterable, Mapping
from contextlib import suppress
from decimal import Decimal
from math import ceil, floor, isnan, log10
from typing import Any, Literal, Never, Unpack, cast, override

from ludic.attrs import AttrText, _GlobalAttrs
from ludic.checks import UnknownAttributeWarning, warn_caller
from ludic.components import ComponentStrict
from ludic.html import b, div, figure, i, li, p, span, strong, style, ul
from ludic.styles.themes import Theme
from ludic.styles.types import Color, CSSProperties, GlobalStyles
from ludic.styles.utils import find_shade, get_contrast, hex_to_rgb, is_dark, rgb_to_hex
from ludic.styles.variables import name_value

from . import shared
from .utils import read_pairs

type Number = float | Decimal | None
type Numbers = Number | Mapping[str, Number]
# Any text can be a name, also a Literal and one of an enum, which mypy does not accept
# here for a ``str``
type BarData = Mapping[Any, Numbers] | Iterable[tuple[str, Numbers]]

# How many characters a phone has next to each other, with a space after each text
_NUMBERS, _NAMES = 36, 32


class _BarChartAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    format: str | Callable[[Any], str] | N
    kinds: Mapping[str, shared.Kind | None] | N


class BarChartAttrs(_BarChartAttrs[str, Never], total=False):
    pass


def _get_fill(theme: Theme, kind: shared.Kind) -> Color:
    """Get the color of a kind for a bar and its number, which is a text."""
    colors = theme.colors
    color: Color = getattr(colors, kind)
    with suppress(ValueError):  # Not a hex code
        areas = [colors.background, colors.card]
        # On a surface with a strong color, only white or black can be read
        if get_contrast(colors.surface, areas[0]) < 2:
            areas.append(colors.surface)
        return Color(find_shade(color, areas, is_dark(areas[0])))
    return color.text


def _get_share(theme: Theme) -> str:
    """Get how much text color a gray needs, so that it has a contrast of 3:1."""
    colors = theme.colors
    areas = (colors.background, colors.card, colors.surface)
    with suppress(ValueError):  # Not a hex code
        for percent in range(0, 100, 5):
            gray = _mix(colors.text, Color("#808080"), percent / 100)
            if all(get_contrast(gray, area) >= 3 for area in areas):
                return f"{percent}%"
    return "50%"


def _mix(color: Color, other: Color, share: float) -> str:
    pairs = zip(hex_to_rgb(color), hex_to_rgb(other), strict=True)
    red, green, blue = (x * share + y * (1 - share) for x, y in pairs)
    return rgb_to_hex((red, green, blue))


def _get_styles(theme: Theme) -> GlobalStyles:
    rows, columns = ".bar-chart-rows", ".bar-chart-cols"
    # In an inverted box, most of a color is the one of the text, as in ``meter``. The
    # numbers have only this one there, because a mix would be hard to read.
    color = (
        "color-mix(in srgb, var(--_ludic-ink) var(--_ludic-mix, 100%), currentcolor)"
    )
    share = name_value(theme, "chart-old", _get_share(theme))
    styles: Any = {
        ".bar-chart": {
            "--_ludic-ink": shared.get_accent(theme),
            "margin-inline": "0",
            "text-align": "start",
            "font-variant-numeric": "tabular-nums",
        },
        ".box.invert .bar-chart": {"--_ludic-mix": "30%", "--_ludic-old": "45%"},
        ".bar-chart *": {"margin": "0", "padding": "0"},
        **{
            f".bar-chart-{kind}": {
                "--_ludic-ink": name_value(
                    theme, f"chart-{kind}", _get_fill(theme, kind)
                )
            }
            for kind in shared.KINDS
        },
        # Not transparent, because the lines are behind it
        ".bar-chart-old": {
            "--_ludic-ink": (
                f"color-mix(in srgb, currentcolor var(--_ludic-old, {share}), gray)"
            ),
            "--_ludic-mix": "100%",
            "--_ludic-dim": "0.6",
        },
        ".bar-chart strong": {"color": "var(--_ludic-ink)"},
        ".bar-chart i": {
            "display": "block",
            "grid-column": "1 / -2",
            "height": "0.9em",
            "background": color,
            "print-color-adjust": "exact",
        },
        "@media (forced-colors: active)": {
            ".bar-chart i": {
                "forced-color-adjust": "none",
                "background": "CanvasText",
                "opacity": "var(--_ludic-dim)",
            },
        },
        ".bar-chart p": {
            "display": "flex",
            "flex-flow": "wrap",
            "gap": "0 1em",
            "margin": "0 0 1ch",
        },
        ".bar-chart p i": {
            "display": "inline-block",
            "width": "0.9em",
            "margin-inline-end": "0.4em",
        },
        # Only for screen readers
        ".bar-chart-text": {
            "position": "absolute",
            "width": "1px",
            "overflow": "hidden",
            "clip-path": "inset(50%)",
        },
        rows: {
            "display": "grid",
            "grid": "auto / fit-content(40%) 1fr auto",
            "gap": "1ch 1em",
            # The size is for places that are as wide as their content
            "container-type": "inline-size",
            "contain-intrinsic-size": "12rem",
        },
        f"{rows} :is(li, [title])": {
            "display": "grid",
            "grid": "auto / subgrid",
            "grid-column": "1 / -1",
            "align-items": "center",
        },
        f"{rows} span:first-child": {
            "grid-row": "1 / span var(--_ludic-bars)",
            "overflow-wrap": "anywhere",
        },
        f"{rows} [title]": {"grid-column": "2 / -1", "text-align": "end"},
        # In a narrow place, the name is above its bars
        "@container (width < 26em)": {
            f"{rows} span:nth-child(n)": {"grid-column": "1 / -1"},
        },
        # The numbers of the lines are next to the list, and one is above the first line
        columns: {
            "display": "flex",
            "gap": "0.6em",
            "margin": "1.5em 0 0",
            "font-size": "0.85em",
        },
        f"{columns} div": {
            "display": "grid",
            "align-content": "space-between",
            "height": "12rem",
            "line-height": "0",
            "text-align": "end",
        },
        f"{columns} ul": {
            "display": "flex",
            "flex": "1",
            "background": "linear-gradient(#8884 1px, #0000 0) 0 12rem",
        },
        f"{columns} li": {
            "display": "grid",
            "grid": "12rem auto / repeat(var(--_ludic-bars), minmax(0, 3.5rem))",
            "flex": "1",
            "width": "0",
            "place-content": "center",
            "align-items": "end",
            "gap": "0.4em 1px",
            "text-align": "center",
            "white-space": "nowrap",
        },
        f"{columns} li span:first-child": {
            "grid-area": "2 / 1 / 3 / -1",
            "justify-self": "center",
        },
        # The second line is hidden
        ".bar-chart-skip": {
            "width": "100%",
            "height": "1lh",
            "overflow": "hidden",
            "white-space": "normal",
        },
    }
    return cast(GlobalStyles, styles)


def _get_size(value: Any) -> float | None:
    """Get the size of a bar, 0 for a value without one and None for a missing one."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None if value is None else 0
    return None if isnan(number) else number if 1e-300 < number < 1e300 else 0


def _get_ticks(highest: float, is_whole: bool) -> list[float]:
    """Get 0 and up to four round numbers, the last one is not below the highest."""
    size = 10.0 ** floor(log10(highest / 4)) if highest else 0.1
    steps = [x * size for x in (1, 2, 2.5, 5, 10) if x * size * 4 >= highest]
    # There is no half of a visitor
    step = next((x for x in steps if x.is_integer() or not is_whole), steps[-1])
    count = min(max(ceil(highest / step), 1), 4)
    ticks = [float(f"{i * step:.6g}") for i in range(count + 1)]
    return [int(x) if x.is_integer() else x for x in ticks]


def _read_data(children: tuple[Any, ...]) -> tuple[Any, ...]:
    """Get the only child, a dictionary or pairs."""
    if len(children) == 1 and isinstance(children[0], Mapping):
        return children
    example = 'BarChart({"Mon": 40, "Tue": 75})'
    pairs = [
        pair
        for pair in read_pairs(children, lambda *pair: (pair,), example)
        if pair is not None
    ]
    if not children or any(not isinstance(x, tuple) or len(x) != 2 for x in pairs):
        raise TypeError(
            f"BarChart() needs a dictionary or a list of pairs, such as {example}."
        )
    return (tuple(pairs),)


def _check_kinds(kinds: Mapping[str, Any], names: list[str], series: list[Any]) -> None:
    """Warn about a name that is certainly a mistake.

    A name can be missing, because there are no numbers for it today.
    """
    similar = {name.strip().casefold(): name for name in names}
    for kind in kinds.keys() - {*names}:
        if kind in series:
            advice = "It is a name in the legend, but a kind is for one bar"
        elif match := similar.get(kind.strip().casefold()):
            advice = f"Did you mean {match!r}?"
        else:
            continue
        warn_caller(
            f"BarChart(kinds=...) has {kind!r}, but there is no such bar. {advice}",
            UnknownAttributeWarning,
        )


class _Chart:
    """What the parts of a chart have to know."""

    def __init__(self, data: Any, attrs: Mapping[str, Any]) -> None:
        # Pairs from a database can have a name twice
        self.data = [
            (str(name), value if isinstance(value, Mapping) else {"": value})
            for name, value in (data.items() if isinstance(data, Mapping) else data)
        ]
        self.series = [*dict.fromkeys(x for _, values in self.data for x in values)]
        self.kinds = {
            str(name): kind for name, kind in (attrs.get("kinds") or {}).items()
        }
        if wrong := {*self.kinds.values()} - {None, *shared.KINDS}:
            expected = ", ".join(map(repr, shared.KINDS))
            raise ValueError(f"BarChart got the kind {wrong.pop()!r}, not {expected}.")
        names = [name for name, _ in self.data]
        _check_kinds(self.kinds, names, self.series)
        format = attrs.get("format") or "{:,}"
        self.format = format if callable(format) else format.format
        self.format(0)  # A mistake in the format is an error, but not one in the data

        numbers = [x for _, values in self.data for x in values.values()]
        sizes = {n: _get_size(x) for n, x in enumerate(numbers)}
        self.highest = max((x or 0 for x in sizes.values()), default=0)
        self.longest = max(map(len, names), default=0)
        self.is_rows = self.longest > 5
        self.ticks: list[float] = []
        texts = [
            len(self.write(x)) for n, x in enumerate(numbers) if sizes[n] is not None
        ]
        width = len(self.data) * (max(texts, default=0) + 1)
        if not self.is_rows and (len(self.series) > 1 or width > _NUMBERS):
            is_whole = all(isinstance(x, int | None) for x in numbers)
            self.ticks = _get_ticks(self.highest, is_whole)
            self.highest = self.ticks[-1]

    def write(self, value: Any) -> str:
        try:
            return str(self.format(value))
        except (TypeError, ValueError, OverflowError):  # Not a number, or infinite
            return str(value)

    def create_mark(
        self, index: int, kind: str | None = None, css: CSSProperties | None = None
    ) -> i:
        if index < len(self.series) - 1:
            kind = "old"
            if index:
                css = cast(Any, {"--_ludic-old": "70%", **(css or {})})
        return i(classes=[f"bar-chart-{kind}"] if kind else [], style=css)

    def create_bar(
        self, name: str, values: Mapping[Any, Any], index: int
    ) -> span | None:
        key = self.series[index]
        value = values.get(key)
        if (size := _get_size(value)) is None:
            return None if self.is_rows else span()  # Its place stays empty
        text, before = self.write(value), f", {key}: " if key else ": "
        kind = self.kinds.get(name) if index == len(self.series) - 1 else None
        share = size / (self.highest or 1)
        length = f"{share:.1%}" if self.is_rows else f"{12 * share:.2f}rem"
        side = "inline-size" if self.is_rows else "block-size"
        # Even a small number has a bar
        css: Any = {side: f"max(2px, {length})" if size else 0}
        number = strong(text, classes=[f"bar-chart-{kind}"]) if kind else b(text)
        parts = [None if self.ticks else number, self.create_mark(index, kind, css)]
        return span(
            span(before, text if self.ticks else None, classes=["bar-chart-text"]),
            parts[::-1] if self.is_rows else parts,
            title=f"{name}{before}{text}",
        )

    def create_items(self) -> list[li]:
        every = ceil(len(self.data) * (self.longest + 1) / _NAMES)
        # After the empty character, a name without a place goes to the second line
        css: Any = {"display": "inline-block", "inline-size": f"{self.longest + 1}ch"}
        names = [
            span(name)
            if self.is_rows or n % every == 0
            else span("\u200b", span(name, style=css), classes=["bar-chart-skip"])
            for n, (name, _) in enumerate(self.data)
        ]
        return [
            li(name, [self.create_bar(*pair, n) for n in range(len(self.series))])
            for name, pair in zip(names, self.data, strict=True)
        ]


class BarChart(ComponentStrict[BarData, BarChartAttrs]):
    """Bars for numbers, from a dictionary or a list of pairs.

    Example usage:

        BarChart({"Mon": 40, "Tue": 75, "Wed": 100})
        BarChart(
            {"Jan": {"2025": 4930, "2026": 4570}, "Feb": {"2025": 8340, "2026": 9000}},
            format="{:,} kWh",
        )
        BarChart({"School": 37, "Fire station": 4}, kinds={"Fire station": "danger"})

    Short names such as "Jan" are below columns. If one has more than five characters,
    the bars are rows. A name can have up to three numbers. The last one has the color,
    or the one of its kind, and the earlier ones are gray. ``None`` has no bar.

    ``format`` is a text for ``str.format`` or a function that writes a number. A chart
    has no title, so put a heading before it or set ``aria_label``.
    """

    classes = ["bar-chart"]
    styles = style.use(_get_styles)

    def __init__(
        self,
        *children: *tuple[BarData],
        **attrs: Unpack[_BarChartAttrs[AttrText, None]],
    ) -> None:
        self._init_element(_read_data(children), attrs)

    @override
    def render(self) -> figure:
        chart = _Chart(self.children[0], self.attrs)
        series, ticks = chart.series, chart.ticks
        legend = [span(chart.create_mark(n), str(x)) for n, x in enumerate(series)]
        css: Any = {"--_ludic-bars": len(series)}
        bars: ul | div
        # Safari reads a list without points only with its role
        if chart.is_rows:
            classes = ["bar-chart-rows"]
            bars = ul(chart.create_items(), role="list", classes=classes, style=css)
        else:
            css["gap"] = f"min(1rem, {25 / (len(chart.data) or 1):.2f}%)"
            # Without numbers next to the lines, only the one at the bottom is there
            space = 12 / (len(ticks) - 1) if ticks else 24
            css["background-size"] = f"100% {space:g}rem"
            lines = [span(chart.write(x)) for x in reversed(ticks)]
            bars = div(
                div(lines, aria_hidden="true") if ticks else None,
                ul(chart.create_items(), role="list", style=css),
                classes=["bar-chart-cols"],
            )
        return figure(
            p(legend) if len(series) > 1 else None,
            bars if chart.data else None,
            **self.attrs_for(figure),
        )
