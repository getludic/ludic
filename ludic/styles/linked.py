"""The styles that an application serves and its pages link to.

``LudicApp`` does it by itself, FastAPI, Starlette and Django with ``LinkedStyles``.

The browser can ask for the styles in another process than the one that rendered the
page: another worker, server or version of the app. That process must have them too, so
a page links only to styles that every process with the same code can make by itself:

- The components and themes are remembered on the first event that the app receives,
  in Django when it loads the middleware. Nothing has been handled yet, so they are
  those created at the start, which are the same everywhere.
- The URL has a hash of the styles. A page links to it only if exactly the same styles
  can be made from what was remembered, and has the styles inside otherwise. This is
  the case for components imported later and for themes created in a handler.
- A process that does not know the hash runs another version of the app. It answers
  with its own styles, which must not be cached.
- The link of a dark theme has the names and hashes of both themes of the page, so every
  process can find what is different between them.

What the dark theme changes and the script are short, but they have files too: so a page
works with the strict policy ``style-src 'self'; script-src 'self'``, which blocks
everything inside of it. The script also does the work of ``ColorSchemeToggle``.
"""

import hashlib
import json
import re
from collections.abc import Generator, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from typing import Any, Final, NamedTuple
from urllib.parse import quote

from ludic.base import BaseElement
from ludic.types import JavaScript

from .collect import (
    CachedStyles,
    collect_styles,
    from_loaded,
    get_loaded_components,
)
from .themes import MADE_THEMES, Theme, get_default_theme
from .variables import get_key

DARK_STYLES_ID = "ludic-dark-styles"
"""The id of the element with the styles of the dark theme, see :class:`Head`."""

COLOR_SCHEME_KEY = "ludic-color-scheme"
"""The localStorage key that remembers the color scheme picked by the visitor."""

# It listens on the document, so also to a switch that htmx adds later, and before
# anything can stop the event. A switch with its own ``on_click`` does not need it. An
# extension of htmx can run the script again, and two listeners would change nothing.
RESTORE_COLOR_SCHEME: Final = JavaScript(
    "(() => {"
    f"const key = {json.dumps(COLOR_SCHEME_KEY)};"
    f"const find = () => document.getElementById({json.dumps(DARK_STYLES_ID)});"
    "const styles = find();"
    "let scheme = null;"
    "try { scheme = localStorage.getItem(key); } catch {}"
    'if (styles && scheme) styles.media = scheme === "dark" ? "all" : "not all";'
    "if (window.ludicColorScheme) return;"
    "window.ludicColorScheme = true;"
    'document.addEventListener("click", event => {'
    "const styles = find();"
    'const button = ".color-scheme-toggle:not([onclick])";'
    "if (!styles || !event.target.closest?.(button)) return;"
    'const dark = styles.media === "all" || (styles.media !== "not all"'
    ' && matchMedia("(prefers-color-scheme: dark)").matches);'
    'styles.media = dark ? "not all" : "all";'
    'try { localStorage.setItem(key, dark ? "light" : "dark"); } catch {}'
    "}, true);"
    "})();"
)
"""The script that restores the scheme and listens to :class:`ColorSchemeToggle`."""

STYLES_PATH: Final = "/_ludic/styles/"

# All styles of themes with the same name are made at once, 13 ms for each. An app
# with a theme for every customer has the values of the others in the page.
_MAX_MADE_THEMES: Final = 20

# Each of them needs 2 kB and 13 ms
_MAX_CHANGES: Final = 64

_NAME: Final = r"([a-zA-Z0-9_-]*)-([0-9a-f]{16})"
_STYLES_FILE: Final = re.compile(rf"{STYLES_PATH}{_NAME}(?:\.{_NAME})?\.css")
_SCRIPT_FILE: Final = re.compile(rf"{STYLES_PATH}color-scheme-([0-9a-f]{{16}})\.js")
_SCRIPT_VERSION: Final = hashlib.sha256(RESTORE_COLOR_SCHEME.encode()).hexdigest()[:16]

# The path prefix of the app that handles the current request and serves the styles.
_APP_PREFIX: ContextVar[str | None] = ContextVar("ludic_app_prefix", default=None)

# Whether the application said that its pages should not link to the styles
_IS_OFF: ContextVar[bool] = ContextVar("ludic_links_are_off", default=False)

# The same prefix, but only while a response is rendered. A page rendered by hand in
# a handler can end up anywhere, e.g. in an email, so it does not link to the styles.
_PAGE_PREFIX: ContextVar[str | None] = ContextVar("ludic_page_prefix", default=None)

# The themes whose styles are in the page only because nothing serves them
_UNLINKED: ContextVar[list[Theme] | None] = ContextVar("ludic_unlinked", default=None)


class ServedStyles(NamedTuple):
    css: str
    is_exact: bool
    """Whether these are the styles the URL was made for, so they never change."""

    media_type: str = "text/css"
    compressed: bytes = b""

    @property
    def cache_control(self) -> str:
        # Not public, because another middleware can add a cookie
        return "private, max-age=31536000, immutable" if self.is_exact else "no-store"

    def encode(self, accept_encoding: str) -> tuple[bytes, dict[str, str]]:
        """Get the content for a browser that accepts these encodings, and headers.

        ``GZipMiddleware`` leaves a response with ``Content-Encoding`` as it is.
        """
        headers = {"Cache-Control": self.cache_control, "Vary": "Accept-Encoding"}
        if self.compressed and _accepts_gzip(accept_encoding):
            return self.compressed, {**headers, "Content-Encoding": "gzip"}
        return self.css.encode(), headers


def _accepts_gzip(accept_encoding: str) -> bool:
    """Check the header of a request. With ``gzip;q=0``, a browser refuses it."""
    for item in accept_encoding.lower().split(","):
        name, *params = (part.strip() for part in item.split(";"))
        if name == "gzip":
            return not any(re.fullmatch(r"q\s*=\s*0(\.0*)?", x) for x in params)
    return False


def _get_slug(theme: Theme) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "-", theme.name)


def _get_themes() -> Iterator[Theme]:
    """Get the default theme, those without arguments and those made at the start."""
    # The references are a copy, because other threads can make themes meanwhile
    made = [theme for ref in MADE_THEMES.valuerefs() if (theme := ref()) is not None]
    yield get_default_theme()

    classes = Theme.__subclasses__()
    for cls in classes:
        classes.extend(cls.__subclasses__())
        try:
            yield cls()
        except Exception:  # noqa: S112
            continue  # An abstract class or one that needs arguments
    yield from made[:_MAX_MADE_THEMES]


class StartupStyles:
    """The styles that can be made from the components and themes loaded so far."""

    def __init__(self) -> None:
        self.components: Sequence[type[BaseElement]] = get_loaded_components()
        themes: list[Theme] = []
        keys: list[Any] = []
        for theme in _get_themes():
            if (key := (theme.name, get_key(theme))) not in keys:
                themes.append(theme)
                keys.append(key)
        # Every page can turn the look of plain elements off
        others = [x.with_plain_elements(not x.style_plain_elements) for x in themes]
        self.themes = themes + others
        self._styles: dict[str, dict[str, CachedStyles]] = {}
        self._made: dict[str, tuple[Theme, CachedStyles]] = {}
        self._compressed: dict[str, bytes] = {}
        self.get_changes = lru_cache(maxsize=_MAX_CHANGES)(self._get_changes)
        # Now, because the default theme can be changed later in this process only
        self.default = self.get(_get_slug(self.themes[0]))

    def get(self, slug: str) -> dict[str, CachedStyles]:
        """Get the styles of the themes with the given name by their version."""
        if not (themes := [t for t in self.themes if _get_slug(t) == slug]):
            return {}
        if slug not in self._styles:
            known: dict[str, CachedStyles] = {}
            for theme in themes:
                try:
                    item = collect_styles(self.components, theme)
                except Exception:  # noqa: S112
                    continue  # Only its own pages raise the error, and not all others
                self._made[item.version] = theme, item
                known[item.version] = item
            self._styles[slug] = known
        return self._styles[slug]

    def serve(
        self, name: str, css: str, is_exact: bool, media_type: str = "text/css"
    ) -> ServedStyles:
        """Get the file with the name, which is compressed only once.

        There is no time in it, so an ``ETag`` that a middleware makes from the bytes
        stays the same after a restart.
        """
        if (compressed := self._compressed.get(name)) is None:
            import gzip  # Only an application that serves the styles needs it

            content = css.encode()
            compressed = gzip.compress(content, mtime=0)
            if len(compressed) >= len(content):  # A theme that changes only one value
                compressed = b""
            self._compressed[name] = compressed
        return ServedStyles(css, is_exact, media_type, compressed)

    def _get_changes(self, version: str, light_version: str) -> str | None:
        """Get what a dark theme changes in a page with a light one."""
        theme, _ = self._made[version]
        light_theme, light_styles = self._made[light_version]
        if theme.look != light_theme.look:
            return None  # No page has them together
        styles = collect_styles(self.components, theme._with_styles_of(light_theme))
        changes = styles.get_changes(light_styles)
        return styles.css if changes is None else changes


_STARTUP: StartupStyles | None = None


def remember_startup_styles() -> None:
    """Remember the loaded components and themes when called for the first time."""
    global _STARTUP
    if _STARTUP is None:
        _STARTUP = StartupStyles()


@contextmanager
def app_serves_styles(root_path: str | None) -> Generator[None]:
    """Let the responses created inside link to the styles, or not with None.

    None is a choice of the application, so there is no warning about it.
    """
    prefix = None
    if root_path is not None:
        prefix = quote(f"/{root_path.strip('/')}".rstrip("/"), safe="/%")
    token, is_off = _APP_PREFIX.set(prefix), _IS_OFF.set(prefix is None)
    try:
        yield
    finally:
        _APP_PREFIX.reset(token)
        _IS_OFF.reset(is_off)


@contextmanager
def rendering_response() -> Generator[list[Theme]]:
    """Let the pages rendered inside link to the styles if the app serves them.

    The list gets the themes of the pages that contain the styles only because nothing
    serves them, and not because somebody wants it. See ``ludic.link_checks``.
    """
    unlinked: list[Theme] = []
    prefix = _APP_PREFIX.get()
    token = _PAGE_PREFIX.set(prefix)
    is_missing = prefix is None and not _IS_OFF.get()
    unlinked_token = _UNLINKED.set(unlinked if is_missing else None)
    try:
        yield unlinked
    finally:
        _PAGE_PREFIX.reset(token)
        _UNLINKED.reset(unlinked_token)


def _get_file_name(theme: Theme) -> str | None:
    """Get the name of the file with its styles, if every process has them."""
    if _STARTUP is None or not (known := _STARTUP.get(slug := _get_slug(theme))):
        return None
    version = from_loaded(cache=True, theme=theme).version
    return f"{slug}-{version}" if version in known else None


def get_styles_path(
    theme: Theme | None, light_theme: Theme | None = None
) -> str | None:
    """Get the path of the styles, or None if they have to be inside of the page.

    With the light theme of the page, they are only what is different in the other one.
    """
    if (prefix := _PAGE_PREFIX.get()) is None:
        if (unlinked := _UNLINKED.get()) is not None and light_theme is None:
            unlinked.append(theme or get_default_theme())
        return None
    if (name := _get_file_name(theme or get_default_theme())) is None:
        return None
    if light_theme is not None:
        if (light_name := _get_file_name(light_theme)) is None:
            return None
        name = f"{name}.{light_name}"
    return f"{prefix}{STYLES_PATH}{name}.css"


def get_script_path() -> str | None:
    """Get the path of the script for the color scheme, or None as for the styles."""
    if (prefix := _PAGE_PREFIX.get()) is None or _STARTUP is None:
        return None
    return f"{prefix}{STYLES_PATH}color-scheme-{_SCRIPT_VERSION}.js"


def find_styles(path: str) -> ServedStyles | None:
    """Find the styles for a path made by :func:`get_styles_path` in any process.

    The script has a path of the same kind, see :func:`get_script_path`.
    """
    if _APP_PREFIX.get() is None or _STARTUP is None:
        return None
    if match := _SCRIPT_FILE.fullmatch(path):
        is_exact = match[1] == _SCRIPT_VERSION
        return _STARTUP.serve(
            "script", RESTORE_COLOR_SCHEME, is_exact, "text/javascript"
        )
    if not (match := _STYLES_FILE.fullmatch(path)):
        return None

    slug, version, light_slug, light_version = match.groups()
    styles = _STARTUP.get(slug)
    if light_version:
        if version in styles and light_version in _STARTUP.get(light_slug):
            changes = _STARTUP.get_changes(version, light_version)
            if changes is not None:
                name = f"{version}.{light_version}"
                return _STARTUP.serve(name, changes, is_exact=True)
    elif found := styles.get(version):
        return _STARTUP.serve(version, found.css, is_exact=True)

    fallback = next(iter((styles or _STARTUP.default).values()), None)
    if fallback is None:  # The default theme has a mistake
        return None
    return _STARTUP.serve(fallback.version, fallback.css, is_exact=False)
