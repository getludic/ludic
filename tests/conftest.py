from collections.abc import Callable, Iterator

import pytest

# Before all tests, so that the order of the styles is the same for any of them
from ludic.catalog import _names  # noqa: F401
from ludic.checks import check_attributes
from ludic.styles import get_default_theme, set_default_theme
from ludic.styles.themes import MADE_THEMES

# Most tests are about production. The tests of the checks turn them on.
check_attributes(False)


@pytest.fixture(autouse=True)
def restore_default_theme() -> Iterator[None]:
    """Do not leave the default theme set by one test to the others."""
    theme = get_default_theme()
    yield
    set_default_theme(theme)


@pytest.fixture
def new_process(monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    """Forget what the previous test loaded, or what another process did."""

    def forget() -> None:
        MADE_THEMES.clear()
        monkeypatch.setattr("ludic.styles.linked._STARTUP", None)
        monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", [])

    forget()
    return forget
