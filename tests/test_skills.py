"""The agent skill must be true: its examples run and what it names exists.

Coding agents copy these examples, so an example using an API that does not
exist teaches them to write code that fails. Every ``python`` code block in
``skills/`` runs on its own, with its own imports:

- A comment ``# → <p>...</p>`` is the HTML of the statement before it.
- Functions named ``test_*`` are called.
"""

import ast
import importlib
import inspect
import linecache
import pkgutil
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from mypy import api
from starlette.testclient import TestClient

import ludic.catalog
from ludic import checks
from ludic.catalog.pages import HtmlPage
from ludic.styles import format_styles
from ludic.styles.collect import from_components
from ludic.styles.themes import get_default_theme, set_default_theme

SKILLS_DIR = Path(__file__).parent.parent / "skills"
SKILL = SKILLS_DIR / "ludic" / "SKILL.md"
REFERENCES = sorted((SKILLS_DIR / "ludic" / "references").glob("*.md"))
PYTHON_BLOCK = re.compile(r"^```python\n(.*?)^```", re.DOTALL | re.MULTILINE)
LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")
RESULT = "# → "


def find_python_blocks() -> Iterator[Any]:
    for path in sorted(SKILLS_DIR.rglob("*.md")):
        text = path.read_text()
        for match in PYTHON_BLOCK.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            name = f"{path.relative_to(SKILLS_DIR.parent)}:{line}"
            yield pytest.param(name, match.group(1), id=name)


BLOCKS = list(find_python_blocks())


def add_checks(code: str) -> ast.Module:
    """Compare the statements with the HTML in the comments after them."""
    lines = code.splitlines()
    module = ast.parse(code)
    body: list[ast.stmt] = []
    found = 0
    for node in module.body:
        body.append(node)
        comment = "".join(lines[node.end_lineno :][:1])
        if comment.startswith(RESULT) and isinstance(node, ast.Expr):
            found += 1
            check = ast.parse(f"check(None, {comment.removeprefix(RESULT)!r})").body[0]
            assert isinstance(check, ast.Expr) and isinstance(check.value, ast.Call)
            check.value.args[0] = node.value
            body[-1] = ast.fix_missing_locations(check)
    assert found == code.count(RESULT), "A result does not follow a statement"
    module.body = body
    return module


def check(element: Any, html: str) -> None:
    # Attributes that are left out can leave a space.
    assert element.to_html().replace(" >", ">") == html


def test_skill_has_python_examples() -> None:
    assert len(BLOCKS) >= 20


@pytest.mark.parametrize(("name", "code"), BLOCKS)
@pytest.mark.filterwarnings("error::ludic.checks.LudicWarning")
@pytest.mark.filterwarnings("error:.*is not compiled:UserWarning")
def test_skill_example_runs(
    name: str, code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    default_theme = get_default_theme()
    monkeypatch.setitem(  # The decorator ``compiled`` reads the source
        linecache.cache, name, (len(code), None, code.splitlines(True), name)
    )
    # Text with elements is an f-string in Ludic 0.5, which is a mistake now.
    checks.check_attributes("# f-string in Ludic 0.5" not in code)
    try:
        namespace: dict[str, Any] = {"__name__": "skill_example", "check": check}
        exec(compile(add_checks(code), name, "exec"), namespace)  # noqa: S102
        for key, value in list(namespace.items()):
            if key.startswith("test_"):
                value()
    finally:
        checks.check_attributes(False)
        # An example may set its own default theme.
        set_default_theme(default_theme)


def test_skill_application_works() -> None:
    # Windows sorts the names of files without regard to capital letters.
    blocks = (block.values for block in BLOCKS)
    code = next(x for name, x in blocks if "SKILL.md" in name and "add_book" in x)
    namespace: dict[str, Any] = {"__name__": "skill_example"}
    exec(compile(code, "SKILL.md", "exec"), namespace)  # noqa: S102
    client = TestClient(namespace["app"])
    page = client.get("/")
    assert page.status_code == 200
    assert 'hx-post="/books"' in page.text and '<a href="/books/1">Emma' in page.text
    response = client.post("/books", data={"title": " ", "year": "x"})
    assert response.status_code == 200
    assert "Fill in this field." in response.text
    assert "Enter a whole number." in response.text and 'value="x"' in response.text
    response = client.post("/books", data={"title": "<Ulysses>", "year": "1922"})
    assert response.status_code == 201
    assert response.headers["HX-Trigger"] == "book-added"
    assert "&lt;Ulysses&gt;</a>" in client.get("/books").text
    assert "<b>&lt;Ulysses&gt;</b> is from 1922." in client.get("/books/2").text
    assert client.get("/books/3").status_code == 404


def write_examples(directory: Path) -> dict[str, str]:
    names = {}
    for number, block in enumerate(BLOCKS):
        name, code = block.values
        module = directory / f"example_{number}.py"
        module.write_text(code)
        names[module.name] = name
    return names


def test_skill_examples_pass_ty(tmp_path: Path) -> None:
    names = write_examples(tmp_path)
    command = [sys.executable, "-m", "ty", "check", "--python", sys.prefix]
    result = subprocess.run(  # noqa: S603
        [*command, "--output-format", "concise", "."],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    output = result.stdout
    for module_name, name in names.items():
        output = output.replace(module_name, name)
    assert output.startswith("All checks passed!"), output + result.stderr


def test_skill_examples_pass_mypy(tmp_path: Path) -> None:
    config = tmp_path / "mypy.ini"
    config.write_text("[mypy]\nstrict = True\nplugins = ludic.mypy_plugin\n")
    names = write_examples(tmp_path)

    output, errors, _ = api.run(
        [
            *("--config-file", str(config), "--cache-dir", str(tmp_path / "cache")),
            *(str(tmp_path / module) for module in names),
        ]
    )
    for module_name, name in names.items():
        output = output.replace(str(tmp_path / module_name), name)
    assert not errors
    assert output.startswith("Success"), output


def test_skill_is_short() -> None:
    """Agents read the whole file for every task, so new text belongs elsewhere."""
    assert len(SKILL.read_bytes()) <= 13_000
    description = SKILL.read_text().split("---")[1].split("metadata:")[0]
    assert len(description) <= 1024  # The limit of the format


@pytest.mark.parametrize("name", ["ludic-components", "ludic-web"])
def test_old_skills_take_no_context(name: str) -> None:
    """Older projects link to these files, and Claude Code does not show them."""
    text = (SKILLS_DIR / name / "SKILL.md").read_text()
    assert "disable-model-invocation: true\nuser-invocable: false\n---" in text
    assert "/skills/ludic/SKILL.md)" in text and len(text) < 500


def test_skill_links_exist() -> None:
    for path in SKILLS_DIR.rglob("*.md"):
        text = re.sub(
            r"^```.*?^```|`.*?`", "", path.read_text(), flags=re.DOTALL | re.M
        )
        for link in LINK.findall(text):
            assert link.startswith("https://") or (path.parent / link).exists(), link


def test_skill_says_when_to_open_each_file() -> None:
    table = SKILL.read_text().split("## Open only when you need it")[1]
    names = re.findall(r"^\| `(.+?)`", table, re.MULTILINE)
    assert sorted(names) == [path.name for path in REFERENCES]


def test_skill_names_the_catalog() -> None:
    """Modules that only repeat plain elements need no list of their components."""
    text = SKILL.read_text().split("## The catalog")[1].split("\n## ")[0]
    named = set()
    for line in text.splitlines():
        for part in re.split(r"(?=`[a-z]+`: )", line.removeprefix("- ")):
            if not (match := re.match(r"`([a-z]+)`: ", part)):
                continue
            named.add(match.group(1))
            module = importlib.import_module(f"ludic.catalog.{match.group(1)}")
            code = " ".join(re.findall(r"`([^`]+)`", part[match.end() :]))
            for name in re.findall(r"\b[A-Z]\w+(?=\(|\b)", re.sub('".*?"', "", code)):
                if name not in ("TypedDict", "None", "True"):
                    assert hasattr(module, name), f"{name} is not in {module.__name__}"
    modules = {module.name for module in pkgutil.iter_modules(ludic.catalog.__path__)}
    repeats = re.search(r"^(`tables`.*?) only write", text, re.MULTILINE)
    assert repeats
    named |= set(re.findall(r"`(\w+)`", repeats[1]))
    assert named == modules - {"utils", "looks"}


def test_skill_names_all_utility_classes() -> None:
    text = (SKILL.parent / "references" / "layout-classes.md").read_text()
    table = text.split("## For any element")[1]
    rows = re.findall(r"^\| (`.*?) \|", table, re.MULTILINE)
    named = {name for row in rows for name in re.findall(r"`([\w-]+)`", row)}
    css = format_styles(from_components(HtmlPage))
    assert named == {
        name for name, rule in re.findall(r"\.([\w-]+) \{(.*?)\}", css) if "!i" in rule
    }


def test_skill_names_variants_of_components() -> None:
    text = (SKILL.parent / "references" / "layout-classes.md").read_text()
    table = text.split("## Variants of one component")[1].split("\n## ")[0]
    catalog = "".join(
        inspect.getsource(importlib.import_module(f"ludic.catalog.{name}"))
        for name in ("layouts", "buttons")
    )
    named = set()
    for component, classes in re.findall(
        r"^\| .*?`(\w+)`.*? \| (.+?) \|$", table, re.M
    ):
        prefix = "btn" if component == "ButtonLink" else component.lower()
        for name in re.findall(r"`([\w-]+)`", classes):
            named.add((prefix, name))
            assert re.search(rf'"\.{prefix}(:not\()?\.{name}', catalog)
    assert len(named) >= 14
