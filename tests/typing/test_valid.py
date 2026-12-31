"""The code that type checkers accept must also work."""

from typing import Any

import pytest

from ludic.styles import format_styles, from_components, from_loaded

from . import valid, valid_styles


@pytest.mark.parametrize("module", [valid, valid_styles])
def test_valid_code_renders(module: Any) -> None:
    for name, value in vars(module).items():
        if isinstance(value, valid.BaseElement):
            assert value.to_html(), name


def test_valid_styles() -> None:
    css = format_styles(from_components(valid_styles.AtRules, valid_styles.Nested))
    assert "@page { size: landscape; margin: 1cm; }" in css
    assert "@page :first { margin: 0; page-orientation: upright; }" in css
    assert ".card { color: black; }\n" in css
    assert ".card:hover { color: red; }" in css
    for theme in valid_styles.themes:
        assert format_styles(from_loaded(theme=theme))
    options = valid_styles.size_field.format("size", "m").to_html()
    assert '<option value="m" selected="selected">Medium</option>' in options
