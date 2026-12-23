"""The Python examples in the agent skills must run and pass mypy.

Coding agents copy these examples, so an example using an API that does not
exist teaches them to write code that fails. Every ``python`` code block in
``skills/*/SKILL.md`` runs on its own, with its own imports.
"""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from mypy import api

from ludic.styles.themes import get_default_theme, set_default_theme

SKILLS_DIR = Path(__file__).parent.parent / "skills"
PYTHON_BLOCK = re.compile(r"^```python\n(.*?)^```", re.DOTALL | re.MULTILINE)


def python_blocks() -> Iterator[Any]:
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        text = path.read_text()
        for match in PYTHON_BLOCK.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            name = f"{path.relative_to(SKILLS_DIR.parent)}:{line}"
            yield pytest.param(name, match.group(1), id=name)


def test_skills_have_python_examples() -> None:
    assert len(list(python_blocks())) >= 10


@pytest.mark.parametrize(("name", "code"), python_blocks())
def test_skill_example_runs(name: str, code: str) -> None:
    default_theme = get_default_theme()
    try:
        exec(compile(code, name, "exec"), {"__name__": "skill_example"})  # noqa: S102
    finally:
        # An example may set its own default theme.
        set_default_theme(default_theme)


def test_skill_examples_pass_mypy(tmp_path: Path) -> None:
    config = tmp_path / "mypy.ini"
    config.write_text("[mypy]\nstrict = True\nplugins = ludic.mypy_plugin\n")
    names = {}
    for number, block in enumerate(python_blocks()):
        name, code = block.values
        module = tmp_path / f"example_{number}.py"
        module.write_text(code)
        names[module.name] = name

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
