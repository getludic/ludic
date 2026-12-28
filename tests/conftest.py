from collections.abc import Iterator

import pytest

from ludic.styles import get_default_theme, set_default_theme


@pytest.fixture(autouse=True)
def restore_default_theme() -> Iterator[None]:
    """Do not leave the default theme set by one test to the others."""
    theme = get_default_theme()
    yield
    set_default_theme(theme)
