"""All components under one name, which are loaded when the first one is used."""

import pkgutil
import subprocess
import sys
from collections import Counter
from importlib import import_module
from inspect import isclass, isfunction
from pathlib import Path

import pytest

from ludic import catalog as c
from ludic.base import BaseElement
from ludic.catalog import _names

MODULES = [
    x.name
    for x in pkgutil.iter_modules(c.__path__)
    if x.name != "utils" and x.name[0] != "_"
]


def run(code: str, path: Path | None = None) -> str:
    """Run the code in a process where nothing has been loaded yet."""
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True, cwd=path
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def test_no_name_is_missing_or_there_twice() -> None:
    names = []
    for name in MODULES:
        module = import_module(f"ludic.catalog.{name}")
        for key, value in vars(module).items():
            if getattr(value, "__module__", "") != module.__name__ or key[0] == "_":
                continue
            is_component = isclass(value) and issubclass(value, BaseElement)
            is_used = key in ("Fields", "FieldMeta", "ColumnMeta")
            is_used |= isfunction(value) and key.startswith("create_")
            if is_component or is_used:
                assert getattr(_names, key, None) is value, f"add {key} to _names.py"
                assert getattr(c, key) is value
                names.append(key)
    assert max(Counter(names).values()) == 1
    assert sorted([*names, "Kind"]) == sorted(c._get_names())  # A type
    assert set(names) <= set(dir(c))


def test_unknown_name() -> None:
    with pytest.raises(AttributeError, match="has no attribute 'Tabel'"):
        c.Tabel  # type: ignore[attr-defined]  # ty: ignore[missing-attribute]  # noqa: B018


def test_one_name_loads_all() -> None:
    code = """
import sys
from ludic import catalog as c
assert not hasattr(c, "Tabel") and not hasattr(c, "__wrapped__")
c.Table
assert "ludic.catalog.quotes" in sys.modules
assert "Quote" in vars(c)
"""
    run(code)


def test_modules_are_loaded_one_by_one() -> None:
    code = """
import sys
from ludic.catalog.pages import HtmlPage
from ludic.catalog import tables
import ludic.catalog.cards
HtmlPage("x").to_html()
assert "ludic.catalog.tables" in sys.modules
assert "ludic.catalog.quotes" not in sys.modules
"""
    run(code)


APP = """
from ludic import catalog as c
from ludic.html import p
from ludic.web import LudicApp

app = LudicApp({options})

@app.get("/")
def index():
    return c.HtmlPage("x", title="x", lang="en")

@app.get("/more")
def more():
    return c.Table([{{"Name": "Ann"}}])
"""


@pytest.mark.parametrize("options", ["", "link_styles=False"])
def test_first_page_has_all_styles(options: str, tmp_path: Path) -> None:
    """Also those of a table that htmx adds to it later."""
    (tmp_path / "shop.py").write_text(APP.format(options=options))
    code = """
import re
from shop import app
from starlette.testclient import TestClient
client = TestClient(app)
first = client.get("/").text
client.get("/more")
assert client.get("/").text == first
link = re.search(r'href="(/_ludic/styles/[^"]+)"', first)
css = client.get(link[1]).text if link else first
print(bool(link), ".table :where(table)" in css)
"""
    assert run(code, tmp_path) == f"{not options} True"


def test_page_without_an_app_has_all_styles(tmp_path: Path) -> None:
    (tmp_path / "shop.py").write_text(APP.format(options=""))
    code = "import shop; print('.table :where(table)' in shop.index().to_html())"
    assert run(code, tmp_path) == "True"


def test_styles_before_the_first_page(tmp_path: Path) -> None:
    """FastAPI and Django serve them from a view, maybe in another process."""
    (tmp_path / "shop.py").write_text(APP.format(options=""))
    code = """
import shop
from ludic.styles import format_styles, from_loaded
print(".table :where(table)" in format_styles(from_loaded(cache=True)))
"""
    assert run(code, tmp_path) == "True"
    # Nobody gets the styles of the catalog without using it
    code = """
import sys
from ludic.html import p
from ludic.styles import from_loaded
from_loaded()
print("ludic.catalog" in sys.modules)
"""
    assert run(code, tmp_path) == "False"
