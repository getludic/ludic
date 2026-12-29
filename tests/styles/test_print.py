"""On paper, nothing can scroll, so what does not fit would be missing."""

import pytest

from ludic.base import BaseElement
from ludic.catalog.layouts import Center, Grid
from ludic.catalog.pages import HtmlPage
from ludic.catalog.tables import Table
from ludic.styles import format_styles, from_components


@pytest.mark.parametrize(
    ("component", "expected"),
    [
        (Table, ".table { overflow: visible; }"),
        (HtmlPage, "pre { white-space: pre-wrap; }"),
        (
            Center,
            ".center:where(:has(table)) { max-inline-size: none; padding-inline: 0; }",
        ),
        (
            Grid,
            ".grid:where(:has(table)) { display: flex; flex-wrap: wrap; } "
            ":where(.grid > *) { flex: 1 1 ",
        ),
    ],
)
def test_everything_fits_on_paper(component: type[BaseElement], expected: str) -> None:
    lines = format_styles(from_components(component)).splitlines()
    [index] = [i for i, line in enumerate(lines) if line.startswith("@media print")]
    assert expected in lines[index]
    # It is after the rules for all media, because it is not stronger than they are
    name = expected.split("{")[0].split(":")[0].strip()
    assert max(i for i, x in enumerate(lines) if x.startswith(f"{name} {{")) < index
