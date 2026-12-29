"""The styles that :class:`ludic.web.LudicApp` serves and its pages link to.

The browser can ask for the styles in another process than the one that rendered the
page: another worker, server or version of the app. That process must have them too, so
a page links only to styles that every process with the same code can make by itself:

- The components and themes are remembered on the first event that the app receives.
  Nothing has been handled yet, so they are those imported at the start, which are the
  same everywhere.
- The URL has a hash of the styles. A page links to it only if exactly the same styles
  can be made from what was remembered, and has the styles inside otherwise. This is
  the case for components imported later and for themes created in a handler.
- A process that does not know the hash runs another version of the app. It answers
  with its own styles, which must not be cached.
"""

import re
from collections.abc import Generator, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Final, NamedTuple
from urllib.parse import quote

from ludic.base import BaseElement

from .collect import (
    CachedStyles,
    from_components,
    from_loaded,
    get_loaded_components,
)
from .themes import Theme, get_default_theme

STYLES_PATH: Final = "/_ludic/styles/"

_STYLES_FILE: Final = re.compile(
    re.escape(STYLES_PATH) + r"([a-zA-Z0-9_-]*)-([0-9a-f]{16})\.css"
)

# The path prefix of the app that handles the current request and serves the styles.
_APP_PREFIX: ContextVar[str | None] = ContextVar("ludic_app_prefix", default=None)

# The same prefix, but only while a response is rendered. A page rendered by hand in
# a handler can end up anywhere, e.g. in an email, so it does not link to the styles.
_PAGE_PREFIX: ContextVar[str | None] = ContextVar("ludic_page_prefix", default=None)


class ServedStyles(NamedTuple):
    css: str
    is_exact: bool
    """Whether these are the styles the URL was made for, so they never change."""


def _get_slug(theme: Theme) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "-", theme.name)


def _get_themes() -> Iterator[Theme]:
    """Get the default theme and every theme that can be created without arguments."""
    yield get_default_theme()

    classes = Theme.__subclasses__()
    for cls in classes:
        classes.extend(cls.__subclasses__())
        try:
            yield cls()
        except Exception:  # noqa: S112
            continue  # An abstract class or one that needs arguments


class StartupStyles:
    """The styles that can be made from the components and themes loaded so far."""

    def __init__(self) -> None:
        self.components: Sequence[type[BaseElement]] = get_loaded_components()
        themes = list(_get_themes())
        # Every page can turn the look of plain elements off
        others = [x.with_plain_elements(not x.style_plain_elements) for x in themes]
        self.themes = themes + others
        self._styles: dict[str, dict[str, CachedStyles]] = {}
        # Now, because the default theme can be changed later in this process only
        self.default = self.get(_get_slug(self.themes[0]))

    def get(self, slug: str) -> dict[str, CachedStyles]:
        """Get the styles of the themes with the given name by their version."""
        if not (themes := [t for t in self.themes if _get_slug(t) == slug]):
            return {}
        if slug not in self._styles:
            styles = [
                CachedStyles(from_components(*self.components, theme=theme))
                for theme in themes
            ]
            self._styles[slug] = {item.version: item for item in styles}
        return self._styles[slug]


_STARTUP: StartupStyles | None = None


def remember_startup_styles() -> None:
    """Remember the loaded components and themes when called for the first time."""
    global _STARTUP
    if _STARTUP is None:
        _STARTUP = StartupStyles()


@contextmanager
def app_serves_styles(root_path: str | None) -> Generator[None]:
    """Let the responses created inside link to the styles, or not with None."""
    prefix = None
    if root_path is not None:
        prefix = quote(f"/{root_path.strip('/')}".rstrip("/"), safe="/%")
    token = _APP_PREFIX.set(prefix)
    try:
        yield
    finally:
        _APP_PREFIX.reset(token)


@contextmanager
def rendering_response() -> Generator[None]:
    """Let the pages rendered inside link to the styles if the app serves them."""
    token = _PAGE_PREFIX.set(_APP_PREFIX.get())
    try:
        yield
    finally:
        _PAGE_PREFIX.reset(token)


def get_styles_path(theme: Theme | None) -> str | None:
    """Get the path of the styles, or None if they have to be inside of the page."""
    if (prefix := _PAGE_PREFIX.get()) is None or _STARTUP is None:
        return None

    theme = theme or get_default_theme()
    slug = _get_slug(theme)
    version = from_loaded(cache=True, theme=theme).version
    if version not in _STARTUP.get(slug):
        return None
    return f"{prefix}{STYLES_PATH}{slug}-{version}.css"


def find_styles(path: str) -> ServedStyles | None:
    """Find the styles for a path made by :func:`get_styles_path` in any process."""
    if _APP_PREFIX.get() is None or _STARTUP is None:
        return None
    if not (match := _STYLES_FILE.fullmatch(path)):
        return None

    slug, version = match.groups()
    styles = _STARTUP.get(slug)
    if found := styles.get(version):
        return ServedStyles(found.css, is_exact=True)

    fallback = next(iter((styles or _STARTUP.default).values()))
    return ServedStyles(fallback.css, is_exact=False)
