"""The examples in ``README.md`` must run and report what they say.

People read the README first and copy from it. The function next to the picture is a
copy from ``examples/books.py``, which ``test_examples.py`` runs.
"""

import re
import runpy
from pathlib import Path

from mypy import api

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text()
BOOKS = (ROOT / "examples" / "books.py").read_text()
# In this order. A new example needs a test too.
INDEX, LINK, ERRORS = re.findall(
    r"^```python\n(.*?)^```", README, re.DOTALL | re.MULTILINE
)
MAX_LINES = 150


def test_readme_is_short() -> None:
    assert len(README.splitlines()) <= MAX_LINES, (
        f"The README has more than {MAX_LINES} lines. It is only for the first minute "
        "of a new visitor. Describe new things on the website (getludic/web) and in "
        "the notes of the release, see AGENTS.md."
    )


def test_code_next_to_the_picture_is_in_the_app() -> None:
    assert f"\n\n\n{INDEX}\n\n" in BOOKS, "Copy the function index from the app"


def test_code_next_to_the_picture_fits() -> None:
    lines = INDEX.splitlines()
    assert len(lines) <= 28
    assert max(map(len, lines)) <= 56


def test_length_of_the_app() -> None:
    assert f"has {len(BOOKS.splitlines())} lines" in README


def test_picture_has_a_caption_that_does_not_wrap() -> None:
    # Without it, GitHub makes the picture 0 px wide on a phone
    assert re.search(r"<img [^>]*books\.png[^>]*>\n\n(\w+&nbsp;){5}\w+\n", README)


def test_linked_files_exist() -> None:
    files = re.findall(
        r"(?:raw\.githubusercontent\.com/getludic/ludic"
        r"|github\.com/getludic/ludic/(?:blob|tree|raw))/main/([^\s)\"#?]+)",
        README,
    )
    assert "docs/assets/books.png" in files
    # The link to the app and the address for uv
    assert files.count("examples/books.py") == 2
    assert [file for file in files if not (ROOT / file).exists()] == []


def test_result_of_the_first_component(tmp_path: Path) -> None:
    code, result = LINK.rstrip().split("\n# ")
    lines = code.splitlines()
    path = tmp_path / "link.py"
    path.write_text("\n".join([*lines[:-1], f"result = {lines[-1]}"]))
    assert runpy.run_path(str(path))["result"] == result


def test_errors(tmp_path: Path) -> None:
    messages = [
        re.sub(r"\n#\s+", " ", message)
        for message in re.findall(r"^# error: (.*(?:\n# .*)*)", ERRORS, re.MULTILINE)
    ]
    assert len(messages) == ERRORS.count("# error:") > 0
    # mypy finds only these errors, so the first component has none
    path = tmp_path / "errors.py"
    path.write_text(f"{LINK}\nfrom ludic.html import button, form\n\n{ERRORS}")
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
