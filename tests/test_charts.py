import re
import warnings
from collections.abc import Iterator
from decimal import Decimal
from random import Random
from typing import Any

import pytest

from ludic.catalog.charts import BarChart, _get_ticks, _mix
from ludic.catalog.shared import KINDS
from ludic.catalog.typography import Paragraph
from ludic.checks import check_attributes
from ludic.html import b
from ludic.styles import format_styles
from ludic.styles.collect import collect_styles, from_components
from ludic.styles.themes import DarkTheme, LightTheme, Theme
from ludic.styles.types import Color
from ludic.styles.utils import get_contrast

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


@pytest.fixture
def checks() -> Iterator[None]:
    check_attributes()
    yield
    check_attributes(False)


def render(data: Any, **attrs: Any) -> str:
    return BarChart(data, **attrs).to_html()


def read(html: str) -> list[str]:
    """Get the text of the rows for a screen reader."""
    items = re.findall(r"<li>(.*?)</li>", html)
    return [re.sub(r"<[^>]*>|\u200b", "", item) for item in items]


def get_lengths(html: str) -> list[str]:
    return re.findall(r"(?:inline|block)-size:(max\(2px, [^)]*\)|0)", html)


def test_columns() -> None:
    html = render({"Mon": 40, "Tue": 75, "Wed": 100})
    assert read(html) == ["Mon: 40", "Tue: 75", "Wed: 100"]
    assert "bar-chart-cols" in html
    assert html.count("<b>") == 3
    assert "aria-hidden" not in html
    assert get_lengths(html) == [f"max(2px, {x}rem)" for x in ("4.80", "9.00", "12.00")]
    assert 'title="Tue: 75"' in html


def test_rows() -> None:
    data = {"School": 37, "Fire station": 24}
    html = render(data, format="{:,} kWh", kinds={"Fire station": "danger"})
    assert read(html) == ["School: 37 kWh", "Fire station: 24 kWh"]
    assert "bar-chart-rows" in html
    assert get_lengths(html) == ["max(2px, 100.0%)", "max(2px, 64.9%)"]
    assert '<strong class="bar-chart-danger">24 kWh</strong>' in html
    assert "<b>37 kWh</b>" in html


def test_two_years() -> None:
    data = {"Jan": {"2025": 4930, "2026": 4570}, "Feb": {"2025": 8340, "2026": None}}
    html = render(data, format="{:,} kWh", kinds={"Jan": "danger"}, aria_label="Power")
    assert read(html) == [
        "Jan, 2025: 4,930 kWh, 2026: 4,570 kWh",
        "Feb, 2025: 8,340 kWh",
    ]
    assert html.startswith('<figure aria-label="Power" class="bar-chart"><p>')
    legend, chart = html.split("</p>")
    assert re.sub("<[^>]*>", "", legend) == "20252026"
    axis = chart.split("</div>")[0]
    assert re.findall(r"<span>([^<]*)", axis) == [
        f"{x} kWh" for x in ("10,000", "7,500", "5,000", "2,500", "0")
    ]
    # The kind belongs to the current year
    assert chart.count("bar-chart-old") == 2
    assert chart.count("bar-chart-danger") == 1


@pytest.mark.parametrize("name", ["Jan", "January"])
def test_three_years(name: str) -> None:
    html = render({name: {"2024": 1, "2025": 2, "2026": 4}})
    assert read(html)[0].startswith(f"{name}, 2024: 1, 2025: 2, 2026: 4")
    is_darker = ["--_ludic-old" in x for x in re.findall(r"<i[^>]*>", html)]
    assert is_darker == [False, True, False] * 2


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"a": None, "b": float("nan")}, ["a", "b"]),
        ({"a": 0, "b": 0}, ["a: 0", "b: 0"]),
        ({"a": -3, "b": 6}, ["a: -3", "b: 6"]),
        ({"a": "12", "b": "x"}, ["a: 12", "b: x"]),
        ({"a": float("inf"), "b": 10**400 // 10**399}, ["a: inf", "b: 10"]),
        ({"a": Decimal("1.50"), "b": 5e-324}, ["a: 1.50", "b: 5e-324"]),
        ({"a": {"x": 0}, "b": {}}, ["a, x: 0", "b"]),
        ({"a": {"x": 1}, "b": 2}, ["a, x: 1", "b: 2"]),
        ({"<b>": 1}, ["&lt;b&gt;: 1"]),
        ({"": 1, 5: 2}, [": 1", "5: 2"]),
    ],
)
def test_data_from_a_database(data: Any, expected: list[str]) -> None:
    html = render(data)
    assert read(html) == expected
    rows = render(data | {"a long name": None})
    assert read(rows) == [*expected, "a long name"]


def test_values_without_a_size_have_no_bar() -> None:
    html = render({"a": 0, "b": -3, "c": None, "d": 1, "e": 1000, "f": "x"})
    assert get_lengths(html) == [
        "0",
        "0",
        "max(2px, 0.01rem)",
        "max(2px, 12.00rem)",
        "0",
    ]


def test_no_data() -> None:
    assert render({}) == '<figure class="bar-chart"></figure>'


def test_format() -> None:
    assert read(render({"a": 1234.5})) == ["a: 1,234.5"]
    assert read(render({"a": 90}, format=lambda x: f"{x // 60} h")) == ["a: 1 h"]
    assert read(render({"a": 1}, format=None, kinds=None)) == ["a: 1"]
    with pytest.raises(ValueError):  # Not only on the day when there is data
        render({}, format="{:kWh}")


def test_wrong_kind() -> None:
    with pytest.raises(ValueError, match="got the kind 'bad', not 'info', 'success'"):
        render({"a": 1}, kinds={"a": "bad"})
    assert "bar-chart-None" not in render({"a": 1}, kinds={"a": None, "b": "danger"})


def test_numbers_have_a_place() -> None:
    """More than fits on a phone gets lines, and the numbers are in the titles."""
    few = render({str(i): 1000 for i in range(6)})
    many = render({str(i): 1000 for i in range(7)})
    assert "aria-hidden" not in few and "<b>" in few
    assert "aria-hidden" in many and "<b>" not in many
    assert read(many)[0] == "0: 1,000"


def test_names_are_left_out_evenly() -> None:
    def get_names(data: Any) -> list[str]:
        return re.findall(r"<li><span>([^<]+)", render(data))

    assert get_names(dict.fromkeys(MONTHS, 1)) == MONTHS[::2]
    assert get_names({str(i): 1 for i in range(1, 32)})[:4] == ["1", "4", "7", "10"]
    assert get_names(dict.fromkeys(MONTHS[:8], 1)) == MONTHS[:8]
    html = render(dict.fromkeys(MONTHS, 1))
    assert [x[:3] for x in read(html)] == MONTHS


@pytest.mark.parametrize(
    ("highest", "is_whole", "expected"),
    [
        (0, True, [0, 1]),
        (1, True, [0, 1]),
        (3, True, [0, 1, 2, 3]),
        (10, True, [0, 5, 10]),
        (100, True, [0, 25, 50, 75, 100]),
        (101, True, [0, 50, 100, 150]),
        (0.3, False, [0, 0.1, 0.2, 0.3]),
        (1, False, [0, 0.25, 0.5, 0.75, 1]),
    ],
)
def test_ticks(highest: float, is_whole: bool, expected: list[float]) -> None:
    assert _get_ticks(highest, is_whole) == expected


def test_random_ticks() -> None:
    random = Random(1)  # noqa: S311
    for _ in range(5000):
        is_whole = random.random() < 0.5
        highest: float = 10 ** random.uniform(*((0, 15) if is_whole else (-299, 299)))
        highest = round(highest) if is_whole else highest
        ticks = _get_ticks(highest, is_whole)
        assert 2 <= len(ticks) <= 5
        assert ticks[0] == 0
        assert highest * (1 - 1e-5) <= ticks[-1] <= max(highest * 2.5, 1)
        assert not is_whole or all(isinstance(x, int) for x in ticks)


def test_names_are_above_the_bars_in_a_narrow_place() -> None:
    """The width of the place counts, because a chart can be in a card."""
    css = format_styles(from_components(BarChart))
    lines = css.splitlines()
    (narrow,) = [x for x in lines if x.startswith("@container")]
    # Both the name and its bars get the whole width, also the bars next to a name
    assert "span:nth-child(n)" in narrow and "grid-column: 1 / -1" in narrow
    (beside,) = [x for x in lines if "grid-column: 2 / -1" in x]
    assert lines.index(narrow) > lines.index(beside)
    # Otherwise, a chart would have no width in a row of a ``Cluster``
    (rows,) = [x for x in lines if x.startswith(".bar-chart-rows {")]
    assert "container-type: inline-size; contain-intrinsic-size: 12rem" in rows
    assert "@media (max-width" not in css


def test_size_of_styles() -> None:
    css = format_styles(collect_styles([BarChart], LightTheme()))
    rest = format_styles(collect_styles([Paragraph], LightTheme()))
    assert "bar-chart" not in rest
    rules = "\n".join(x for x in css.splitlines() if "bar-chart" in x)
    assert len(rules) <= 2700
    assert "bar-chart" in format_styles(from_components(BarChart))


@pytest.mark.parametrize("theme", [LightTheme(), DarkTheme()], ids=["light", "dark"])
def test_bars_are_visible_everywhere(theme: Theme) -> None:
    colors, rules = theme.colors, from_components(BarChart, theme=theme)
    css = format_styles(rules)
    fills = re.findall(r"--_ludic-ink: (#\w+);", css)
    assert len(fills) == 1 + len(KINDS)
    old = re.search(r"currentcolor var\(--_ludic-old, (\d+)%", css)
    inverted = re.search(r"--_ludic-mix: (\d+)%; --_ludic-old: (\d+)%", css)
    assert old and inverted
    gray = Color("#808080")

    for area in (colors.background, colors.card, colors.surface):
        for fill in map(Color, fills):
            assert get_contrast(fill, area) >= 3
        for share in (int(old[1]), 70):
            assert get_contrast(_mix(colors.text, gray, share / 100), area) >= 3
    # The texts of an inverted box have the color of ``surface``
    for fill in map(Color, fills):
        color = _mix(fill, colors.surface, int(inverted[1]) / 100)
        assert get_contrast(color, colors.text) >= 3
    for share in (int(inverted[2]), 70):
        color = _mix(colors.surface, gray, share / 100)
        assert get_contrast(color, colors.text) >= 3


def test_bars_on_paper_and_in_forced_colors() -> None:
    css = format_styles(from_components(BarChart))
    assert "print-color-adjust: exact" in css
    assert "forced-color-adjust: none; background: CanvasText" in css


def test_all_forms_of_data_are_the_same() -> None:
    data = {"Mon": 40, "Tue": None}
    pairs = list(data.items())
    expected = render(data)
    for same in (pairs, tuple(pairs), iter(pairs), data.items(), [None, *pairs]):
        chart = BarChart(same)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
        assert chart.to_html() == chart.to_html() == expected
    assert render([[*pair] for pair in pairs]) == expected
    assert render([]) == render(None) == render({})
    # A name can be missing in a database, or be there twice
    assert read(render([("Mon", 1), (None, 2), ("Mon", 3)])) == [
        "Mon: 1",
        "None: 2",
        "Mon: 3",
    ]
    assert read(render([("Mon", {"a": 1, "b": 2})])) == ["Mon, a: 1, b: 2"]


@pytest.mark.parametrize("children", [(), ("x",), (5,), ([1, 2],), (b("x"),)])
def test_no_data_at_all(children: Any) -> None:
    with pytest.raises(TypeError, match=r"such as BarChart\(\{"):
        BarChart(*children)


def test_kinds_with_a_mistake(checks: None) -> None:
    def get_warnings(data: Any, *names: str) -> list[str]:
        with warnings.catch_warnings(record=True) as found:
            warnings.simplefilter("always")
            render(data, kinds=dict.fromkeys(names, "danger"))
        return [str(x.message) for x in found]

    [text] = get_warnings({"Fire station": 1}, "fire station ")
    assert "there is no such bar. Did you mean 'Fire station'?" in text
    [text] = get_warnings({"Jan": {"2025": 1, "2026": 2}}, "2026")
    assert "It is a name in the legend" in text
    # Nobody is late today
    assert get_warnings({"paid": 1}, "late", "paid") == []
    assert get_warnings({}, "late") == []
