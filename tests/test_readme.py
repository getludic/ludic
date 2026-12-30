"""The examples in ``README.md`` must run and report what they say.

People read the README first and copy from it. The application is a copy of
``examples/boats.py``.
"""

import re
import runpy
from pathlib import Path
from typing import Any

from mypy import api
from starlette.testclient import TestClient

from ludic.styles.themes import get_default_theme

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text("utf-8")
BOATS = (ROOT / "examples" / "boats.py").read_text("utf-8")
PICTURES = "docs/assets/boats.png", "docs/assets/looks.jpg"
# In this order. A new example needs a test too.
APP, LOOK, LINK, ERRORS = re.findall(
    r"^```python\n(.*?)^```", README, re.DOTALL | re.MULTILINE
)
MAX_LINES = 150


def test_readme_is_short() -> None:
    assert len(README.splitlines()) <= MAX_LINES, (
        f"The README has more than {MAX_LINES} lines. It is only for the first minute "
        "of a new visitor. Describe new things on the website (getludic/web) and in "
        "the notes of the release, see AGENTS.md."
    )


def test_app_is_the_whole_example() -> None:
    # The file has only the lines for uv and the start of the server in addition
    app = BOATS.split("# ///\n")[1]
    app, end = app.split('\n\nif __name__ == "__main__":\n')
    assert APP == app.replace("import uvicorn\n\n", ""), "Copy the app from the example"
    assert end == "    uvicorn.run(app)\n"


def test_app_runs() -> None:
    names: dict[str, Any] = {}
    exec(APP, names)  # noqa: S102
    with TestClient(names["app"]) as client:
        assert "€9<" in client.get("/").text
        assert "€18<" in client.get("/?hours=2").text


def test_line_with_the_look() -> None:
    names: dict[str, Any] = {}
    exec(APP, names)  # noqa: S102
    exec(LOOK, names)  # noqa: S102
    assert get_default_theme().look == "newspaper"


def test_pictures_are_small() -> None:
    for name in PICTURES:
        assert (ROOT / name).stat().st_size < 200_000, name


def test_linked_files_exist() -> None:
    files = re.findall(
        r"(?:raw\.githubusercontent\.com/getludic/ludic"
        r"|github\.com/getludic/ludic/(?:blob|tree|raw))/main/([^\s)\"#?]+)",
        README,
    )
    assert {*PICTURES} <= {*files}
    # The link to the app and the address for uv
    assert files.count("examples/boats.py") == 2
    assert [file for file in files if not (ROOT / file).exists()] == []


def test_result_of_the_first_component(tmp_path: Path) -> None:
    code, result = LINK.rstrip().split("\n# ")
    lines = code.splitlines()
    path = tmp_path / "link.py"
    path.write_text("\n".join([*lines[:-1], f"result = {lines[-1]}"]), "utf-8")
    assert runpy.run_path(str(path))["result"] == result


def test_errors(tmp_path: Path) -> None:
    messages = [
        re.sub(r"\n#\s+", " ", message)
        for message in re.findall(r"^# error: (.*(?:\n# .*)*)", ERRORS, re.MULTILINE)
    ]
    assert len(messages) == ERRORS.count("# error:") > 0
    # mypy finds only these errors, so the first component has none
    path = tmp_path / "errors.py"
    path.write_text(f"{LINK}\nfrom ludic.html import button\n\n{ERRORS}", "utf-8")
    config = tmp_path / "mypy.ini"
    config.write_text("[mypy]\nstrict = True\nplugins = ludic.mypy_plugin\n")
    output, problems, _ = api.run(
        [
            "--config-file",
            str(config),
            "--cache-dir",
            str(tmp_path / "cache"),
            str(path),
        ]
    )
    assert not problems
    assert output.count(": error: ") == len(messages), output
    for message in messages:
        assert f": error: {message}" in output
