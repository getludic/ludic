"""The agent skill must be true: its examples run and what it names exists.

Coding agents copy these examples, so an example using an API that does not
exist teaches them to write code that fails. Every ``python`` code block in
``skills/`` runs on its own, with its own imports:

- A comment ``# → <p>...</p>`` is the HTML of the statement before it.
- Functions named ``test_*`` are called.
"""

import ast
import linecache
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, get_args

import pytest
from mypy import api
from starlette.testclient import TestClient

import ludic.catalog
import ludic.html
from ludic import checks
from ludic.catalog import forms
from ludic.catalog.pages import HtmlPage
from ludic.styles import format_styles, themes
from ludic.styles.collect import from_components
from ludic.styles.themes import Look, get_default_theme, set_default_theme

from . import component_list

SKILLS_DIR = Path(__file__).parent.parent / "skills"
SKILL = SKILLS_DIR / "ludic" / "SKILL.md"
REFERENCES = sorted((SKILLS_DIR / "ludic" / "references").glob("*.md"))
PYTHON_BLOCK = re.compile(r"^```python\n(.*?)^```", re.DOTALL | re.MULTILINE)
LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")
RESULT = "# → "


def find_python_blocks() -> Iterator[Any]:
    for path in sorted(SKILLS_DIR.rglob("*.md")):
        text = path.read_text("utf-8")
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
    code = next(code for _, code in (b.values for b in BLOCKS) if "COURSES" in code)
    default_theme = get_default_theme()
    namespace: dict[str, Any] = {"__name__": "skill_example"}
    try:
        exec(compile(code, "SKILL.md", "exec"), namespace)  # noqa: S102
        client = TestClient(namespace["app"])
        for path in ("/", "/courses/1", "/thanks", "/bookings"):
            check_links(client, path)

        sent = {"name": " ", "email": "ann@example.com", "places": "2"}
        response = client.post("/courses/1", data=sent)
        assert response.status_code == 200 and "Fill in this field." in response.text
        assert 'value="ann@example.com"' in response.text
        sent["name"] = "<Ann>"
        for places in ("0", "9"):
            response = client.post("/courses/1", data=sent | {"places": places})
            assert "There are not so many." in response.text

        response = client.post("/courses/1", data=sent)
        assert response.url.path == "/thanks"
        assert client.get("/").text.count("Book a place") == 2
        client.post("/courses/1", data=sent | {"places": "6"})
        assert client.get("/").text.count("Book a place") == 1
        assert "&lt;Ann&gt;" in client.get("/bookings?q=ann").text
        assert "No bookings." in client.get("/bookings?q=bob").text
        assert client.get("/courses/9").status_code == 404
        assert client.post("/courses/9", data=sent).status_code == 404
    finally:
        set_default_theme(default_theme)


def check_links(client: TestClient, path: str) -> None:
    """Every link leads to a page, and to an element that is there."""
    links = set(re.findall(r'<a [^>]*?href="([^"]+)"', client.get(path).text))
    assert links
    for link in links:
        page, _, name = link.partition("#")
        response = client.get(page or path)
        assert response.status_code == 200, link
        assert not name or f'id="{name}"' in response.text, link


def test_skill_examples_are_flat() -> None:
    """Every part of a page has a name, and one statement puts them together."""
    for name, code in (block.values for block in BLOCKS):
        for node in ast.walk(ast.parse(code)):
            if isinstance(node, ast.Assign | ast.Return | ast.Expr):
                assert get_depth(node) <= 3, f"{name}, line {node.lineno}"


CATALOG = ludic.catalog._get_names()


def get_depth(node: ast.AST) -> int:
    """Count the elements in each other, other calls are only values."""
    name = ast.unparse(node.func) if isinstance(node, ast.Call) else ""
    is_element = name.startswith("c.") or name in CATALOG
    is_element = is_element or hasattr(ludic.html, name)
    inner = max(map(get_depth, ast.iter_child_nodes(node)), default=0)
    return inner + is_element


def write_examples(directory: Path) -> dict[str, str]:
    names = {}
    for number, block in enumerate(BLOCKS):
        name, code = block.values
        module = directory / f"example_{number}.py"
        module.write_text(code, "utf-8")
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


def test_looks_are_the_same_in_the_docstring() -> None:
    rows = re.findall(
        r'^\| `"(\w+)"` \| (.+) \|$', SKILL.read_text("utf-8"), re.MULTILINE
    )
    # "1.6" is only for finished applications, so it is not in the table
    assert {name for name, _ in rows} == {*get_args(Look.__value__)} - {"1.6"}
    source = " ".join(Path(themes.__file__).read_text("utf-8").split())
    for name, text in rows:
        assert f'- ``"{name}"``: {text.replace("`", "``")}. ' in source, name


def test_skill_is_short() -> None:
    """Agents read the whole file for every task, so new text belongs elsewhere."""
    assert len(SKILL.read_text("utf-8").encode()) <= 14_500
    description = SKILL.read_text("utf-8").split("---")[1].split("metadata:")[0]
    assert len(description) <= 1024  # The limit of the format


@pytest.mark.parametrize("name", ["ludic-components", "ludic-web"])
def test_old_skills_take_no_context(name: str) -> None:
    """Older projects link to these files, and Claude Code does not show them."""
    text = (SKILLS_DIR / name / "SKILL.md").read_text("utf-8")
    assert "disable-model-invocation: true\nuser-invocable: false\n---" in text
    assert "/skills/ludic/SKILL.md)" in text and len(text) < 500


def test_functions_take_the_same_children_as_elements() -> None:
    """Agents copy the signature, and then a list or ``None`` would be an error."""
    found = [
        line
        for path in SKILLS_DIR.rglob("*.md")
        for line in path.read_text("utf-8").splitlines()
        if "*children: " in line and "__init__" not in line
    ]
    assert len(found) >= 2
    for line in found:
        assert "*children: Nested[AnyChildren | None]" in line, line


def test_skill_links_exist() -> None:
    for path in SKILLS_DIR.rglob("*.md"):
        text = re.sub(
            r"^```.*?^```|`.*?`", "", path.read_text("utf-8"), flags=re.DOTALL | re.M
        )
        for link in LINK.findall(text):
            assert link.startswith("https://") or (path.parent / link).exists(), link


def test_skill_says_when_to_open_each_file() -> None:
    table = SKILL.read_text("utf-8").split("## More in `references`")[1]
    names = re.findall(r"^\| `(.+?)`", table, re.MULTILINE)
    assert sorted(names) == [path.name for path in REFERENCES]


def test_skill_names_the_catalog() -> None:
    names = set(re.findall(r"\bc\.([A-Za-z]\w+)", SKILL.read_text("utf-8")))
    assert len(names) >= 20 and names <= set(CATALOG)


def test_list_of_components_is_complete() -> None:
    """Agents read it instead of the source, so it has every name and argument."""
    listed = {x for names in component_list.WORDS for x in names.split(", ")}
    listed |= {"Sidebar", "Tab", "Title", "Kind"}  # In the line of another one
    assert {x for x in listed if x[0] != "#"} == set(CATALOG)
    text = component_list.PATH.read_text("utf-8")
    assert text == component_list.write_list(), "Run python -m tests.component_list"
    assert len(text.encode()) <= 6_250


def test_list_of_components_has_the_values_without_an_argument() -> None:
    text = component_list.PATH.read_text("utf-8")
    for name, value in (
        ("Switcher", 'threshold="40rem"'),
        ("Grid", 'cell_size="250px"'),
    ):
        assert f"`{name}(" in text
        line = text.split(f"`{name}(")[1].split("`")[0]
        assert value in line, line
    # They are those of the theme and of the code
    get = component_list.get_defaults
    theme = get_default_theme()
    grid = get(ludic.catalog.Grid, ["cell_size", "columns", "gap"])
    assert grid == {"cell_size": f'"{theme.layouts.grid.cell_size}"', "gap": '"xl"'}
    assert get(ludic.catalog.Pagination, ["previous", "page"]) == {
        "previous": '"Previous"'
    }
    assert get(ludic.catalog.HtmlPage, ["load_styles", "compact"]) == {
        "load_styles": "True"
    }


def test_list_of_components_can_be_copied() -> None:
    text = component_list.PATH.read_text("utf-8")
    # Without the arguments at the start of a line
    text = re.sub(r"^- `[A-Z][^`]*`", "", text, flags=re.MULTILINE)
    known: dict[str, Any] = {**vars(ludic.html), "title": "Shop"}
    known |= {name: getattr(ludic.catalog, name) for name in CATALOG}
    known |= {"content": "Text"}
    codes = re.findall(r"`([A-Z]\w+\([^`]*\"[^`]*\))`", text)
    assert len(codes) >= 6
    for code in codes:
        assert eval(code, known).to_html(), code  # noqa: S307
    field = next(line for line in text.splitlines() if line.startswith("- `field("))
    known_attrs = {"options", *forms._OneFieldAttrs.__annotations__}
    named = {*re.findall(r"(\w+)=", field), *re.findall(r"`(\w+)`", field)}
    assert named - {"input", "textarea", "checkbox", "radio", "None"} <= known_attrs


def test_skill_catalog_can_be_copied() -> None:
    """What the table says to write is code that renders."""
    text = SKILL.read_text("utf-8").split("## The catalog")[1].split("\n## ")[0]
    codes = [
        x for x in re.findall(r"`([^`\n]+)`", text) if re.match(r"c\.\w+\(|sec|div", x)
    ]
    assert len(codes) >= 20
    names = "button buttons cards content facts left lines links name price right "
    names += "sections table text title top"
    known: dict[str, Any] = {**vars(ludic.html), "c": ludic.catalog}
    known |= {name: ludic.html.b(name) for name in names.split()}
    known |= {"rows": [{"Total": 1}], "title": "Shop"}
    known["request"] = SimpleNamespace(url="/orders?page=2")
    for code in codes:
        if code != "section":
            assert eval(code, known).to_html(), code  # noqa: S307


def test_skill_names_all_utility_classes() -> None:
    text = (SKILL.parent / "references" / "layout-classes.md").read_text("utf-8")
    table = text.split("## For any element")[1]
    rows = re.findall(r"^\| (`.*?) \|", table, re.MULTILINE)
    named = {name for row in rows for name in re.findall(r"`([\w-]+)`", row)}
    css = format_styles(from_components(HtmlPage))
    assert named == {
        name for name, rule in re.findall(r"\.([\w-]+) \{(.*?)\}", css) if "!i" in rule
    }
