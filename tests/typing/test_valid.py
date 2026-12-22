"""The code that type checkers accept must also work."""

from . import valid


def test_valid_code_renders() -> None:
    for name, value in vars(valid).items():
        if isinstance(value, valid.BaseElement):
            assert value.to_html(), name
