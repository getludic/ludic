"""The examples in ``README.md`` must run, pass mypy and report what they say.

People read the README first and copy from it. The code next to the picture is a part
of the app in "Try It", so it must be the same.
"""

import re
import runpy
import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from mypy import api
from starlette.testclient import TestClient

from ludic import html
from ludic.checks import UnknownAttributeWarning, check_attributes

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text()
BLOCKS = re.findall(r"^```(\w*)\n(.*?)^```", README, re.DOTALL | re.MULTILINE)
PYTHON: list[str] = [code for language, code in BLOCKS if language == "python"]


def get_block(text: str) -> str:
    """Get the only Python example with the text."""
    (code,) = (code for code in PYTHON if text in code)
    return code


INDEX = PYTHON[0]
APP = get_block("# /// script")
LINK = get_block("class Link(")
ERRORS = get_block("# error:")
UPGRADE = get_block("# 0.5")
# The others are examples on their own
EXAMPLES = [
    code for code in PYTHON if code not in (INDEX, ERRORS, UPGRADE) and "import" in code
]


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    """Turn on the checks, so that an example with a warning fails."""
    check_attributes()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        yield
    check_attributes(False)


def run(code: str, directory: Path) -> dict[str, Any]:
    # ``compiled`` reads the source from the file
    path = directory / "readme_example.py"
    path.write_text(code)
    return runpy.run_path(str(path))


def run_mypy(directory: Path, config: str = "[mypy]\n") -> str:
    """Check every Python file in the directory."""
    ini = directory / "mypy.ini"
    ini.write_text(config)
    options = ["--config-file", str(ini), "--cache-dir", str(directory / "cache")]
    output, errors, _ = api.run([*options, *map(str, directory.glob("*.py"))])
    assert not errors
    return output.replace(f"{directory}/", "")


PLUGIN = "[mypy]\nstrict = True\nplugins = ludic.mypy_plugin\n"


def test_every_python_example_is_tested() -> None:
    assert sorted(PYTHON) == sorted([INDEX, ERRORS, UPGRADE, *EXAMPLES])


def test_code_next_to_the_picture_is_in_the_app() -> None:
    assert f"\n\n\n{INDEX}\n\n" in APP, "Copy the function index from the app"


def test_code_next_to_the_picture_fits() -> None:
    lines = INDEX.splitlines()
    assert len(lines) <= 28
    assert max(map(len, lines)) <= 56


def test_picture_has_a_caption_that_does_not_wrap() -> None:
    # Without it, GitHub makes the picture 0 px wide on a phone
    assert re.search(r"<img [^>]*books\.png[^>]*>\n\n(\w+&nbsp;){5}\w+\n", README)


def test_picture_exists() -> None:
    pictures = re.findall(r"ludic/main/(docs/assets/[\w.-]+)", README)
    assert "docs/assets/books.png" in pictures
    for picture in pictures:
        assert (ROOT / picture).is_file()


def test_app(tmp_path: Path) -> None:
    client = TestClient(run(APP, tmp_path)["app"])
    assert "<td>Dracula</td><td>1897</td>" in client.get("/").text

    book = {"title": "<Ulysses>", "year": "1922"}
    row = "<tr><td>&lt;Ulysses&gt;</td><td>1922</td></tr>"
    assert client.post("/books", data=book).text == row
    assert f"{row}</tbody>" in client.get("/").text


def test_app_with_a_typo(tmp_path: Path) -> None:
    (message,) = re.findall(r"^# (app\.py:.*)$", README, re.MULTILINE)
    (tmp_path / "app.py").write_text(APP.replace("hx_swap", "hx_swp"))
    assert message in run_mypy(tmp_path)


@pytest.mark.parametrize("code", EXAMPLES)
def test_example_runs(code: str, tmp_path: Path) -> None:
    run(code, tmp_path)


def test_examples_pass_mypy(tmp_path: Path) -> None:
    for number, code in enumerate(EXAMPLES):
        (tmp_path / f"example_{number}.py").write_text(code)
    output = run_mypy(tmp_path, config=PLUGIN)
    assert output.startswith("Success"), output


def test_result_of_the_first_component(tmp_path: Path) -> None:
    code, result = LINK.rstrip().split("\n# ")
    lines = code.splitlines()
    scope = run("\n".join([*lines[:-1], f"result = {lines[-1]}"]), tmp_path)
    assert scope["result"] == result


def test_errors(tmp_path: Path) -> None:
    messages = [
        re.sub(r"\n#\s+", " ", message)
        for message in re.findall(r"^# error: (.*(?:\n# .*)*)", ERRORS, re.MULTILINE)
    ]
    assert len(messages) == ERRORS.count("# error:")
    code = f"{LINK}\nfrom ludic.html import br, button, div\n\n{ERRORS}"
    (tmp_path / "errors.py").write_text(code)
    output = run_mypy(tmp_path, config=PLUGIN)
    assert output.count(": error: ") == len(messages)
    for message in messages:
        assert f": error: {message}" in output


@pytest.mark.filterwarnings("ignore::ludic.checks.LudicWarning")
def test_upgrade() -> None:
    check_attributes(False)
    old, new = (line.split("  #")[0] for line in UPGRADE.splitlines())
    scope = vars(html)
    assert eval(old, scope).to_html() == (  # noqa: S307
        "<div>Hello &lt;b&gt;World&lt;/b&gt;</div>"
    )
    assert eval(new, scope).to_html() == "<div>Hello <b>World</b></div>"  # noqa: S307


def test_warning() -> None:
    (message,) = re.findall(r"UnknownAttributeWarning: (.*)", README)
    with pytest.warns(UnknownAttributeWarning) as caught:
        html.button("Save", **{"hx_pst": "/"})  # type: ignore[arg-type]
    assert str(caught[0].message) == message


def test_short_examples_in_the_text() -> None:
    from ludic.web import LudicApp

    app = LudicApp()

    @app.get("/users/{id:int}")
    def detail(id: int) -> tuple[html.li, int]:
        return html.li("Pen"), 201

    assert "`request.url_path_for(detail, id=7)`" in README
    assert app.url_path_for(detail, id=7) == "/users/7"
    assert '`return li("Pen"), 201`' in README
    response = TestClient(app).get("/users/7")
    assert (response.status_code, response.text) == (201, "<li>Pen</li>")
