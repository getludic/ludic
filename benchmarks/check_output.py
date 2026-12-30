"""Check that another version of Ludic renders exactly the same HTML.

    python -m benchmarks.check_output path/to/other/version

Both versions render random trees of elements and catalog components with hostile
values, and the test suite of this version runs with both of them while the HTML of
every element that a test renders is recorded. Exceptions are compared too.
"""

import argparse
import contextlib
import inspect
import json
import os
import random
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from string.templatelib import Interpolation, Template
from typing import Any

import pytest

import ludic.html
from ludic.base import BaseElement
from ludic.catalog import buttons, cards, headers, items, layouts, lists, typography
from ludic.components import BaseComponent, Blank, Block, Component, Inline
from ludic.styles.themes import DarkTheme
from ludic.types import Safe

ROOT = Path(__file__).parent.parent

TEXTS = (
    "",
    "text",
    "<script>alert(1)</script>",
    "a & b",
    "&amp;",
    "\"quoted\" 'single'",
    '"><img src=x onerror=alert(1)>',
    "</style></title>",
    "žluťoučký 🐎 \x00\n\t",
    "javascript:alert(1)",
)


class HostileText:
    def __repr__(self) -> str:
        return "<repr>"

    def __str__(self) -> str:
        return '<i>"&'


class HostileStr(str):
    """A subclass of ``str`` which is not safe."""


class Markup:
    def __repr__(self) -> str:
        return "<Markup>"

    def __html__(self) -> str:
        return "<b>&amp;</b>"


class CustomHtml(ludic.html.div):
    """An element with its own ``to_html``, which has to be used everywhere."""

    def to_html(self) -> str:
        return f"[{super().to_html()}]"


class Themed(Component[Any, Any]):
    classes = ["themed"]

    def render(self) -> BaseElement:
        return Block(*self.children, title=self.theme.name, **self.attrs)


class Failing(Component[Any, Any]):
    def render(self) -> BaseElement:
        raise ValueError("failed")


ELEMENTS: list[Any] = [
    cls
    # The list must be the same for both versions, wherever they define an element.
    for name, cls in sorted(inspect.getmembers(ludic.html, inspect.isclass))
    if issubclass(cls, BaseElement)
    and cls.__module__ in ("ludic.html", "ludic.svg")
    and not name.startswith("_")
    and cls is not ludic.html.style
]
COMPONENTS: list[Any] = [
    Block,
    Inline,
    Themed,
    CustomHtml,
    buttons.Button,
    buttons.ButtonPrimary,
    cards.Card,
    headers.H2,
    items.Key,
    layouts.Box,
    layouts.Cluster,
    layouts.Stack,
    lists.Item,
    typography.Code,
    typography.Paragraph,
]
ATTR_NAMES = (
    *("id", "class_", "classes", "class", "style", "title", "lang", "alt", "value"),
    *("type", "for_", "href", "download", "popover", "hidden", "selected", "required"),
    *("hx_get", "hx_boost", "hx_on_click", "hx-post", "aria_label", "aria_hidden"),
    *("data_id", "on_click", "custom_attr", "_leading", "_", "x-data", "@click"),
    *("dataset", "attrs", "a b", 'a"b', "a>b", "a=b", "a/b", "tabindex", "content"),
)


def random_value(rng: random.Random, depth: int = 0) -> Any:
    """Get a random value of an attribute."""
    kind = rng.randrange(14 if depth == 0 else 9)
    match kind:
        case 0 | 1 | 2:
            return rng.choice(TEXTS)
        case 3:
            return rng.choice((True, False, None))
        case 4:
            return rng.choice((0, 1, -5, 1.5, float("inf")))
        case 5:
            return Safe(rng.choice(TEXTS))
        case 6:
            return HostileStr(rng.choice(TEXTS))
        case 7:
            return rng.choice((HostileText(), Markup()))
        case 8:
            return random_template(rng, lambda: random_value(rng, 1))
        case 9 | 10:
            return [random_value(rng, 1) for _ in range(rng.randrange(4))]
        case 11:
            return tuple(random_value(rng, 1) for _ in range(rng.randrange(3)))
        case _:
            keys = ("color", "user_id", "a-b", 'x"y', "x>y", "a")
            return {
                rng.choice(keys): random_value(rng, 1) for _ in range(rng.randrange(4))
            }


def random_attrs(rng: random.Random) -> dict[str, Any]:
    names = rng.sample(ATTR_NAMES, rng.choice((0, 0, 1, 1, 2, 3, 5)))
    return {name: random_value(rng) for name in names}


def random_template(rng: random.Random, get_value: Callable[[], Any]) -> Template:
    parts: list[str | Interpolation[Any]] = []
    for _ in range(rng.randrange(4)):
        if rng.random() < 0.7:
            parts.append(rng.choice(TEXTS))
        conversion: Any = rng.choice((None, None, None, "r", "s", "a"))
        format_spec = rng.choice(("", "", "", ">10", ".2f"))
        parts.append(Interpolation(get_value(), "x", conversion, format_spec))
    return Template(*parts)


def random_child(rng: random.Random, depth: int) -> Any:
    kind = rng.randrange(12)
    match kind:
        case 0 | 1 | 2:
            return rng.choice(TEXTS)
        case 3:
            return random_value(rng)
        case 4:
            return random_template(rng, lambda: random_child(rng, depth + 1))
        case 5:
            return rng.choice((Markup(), HostileText(), Safe("<b>"), 5, True, 2.5))
        case _:
            return random_tree(rng, depth + 1)


def random_tree(rng: random.Random, depth: int = 0) -> Any:
    """Build a random tree, which can be invalid and fail when it is rendered."""
    if rng.random() < 0.003:
        return Failing()
    if rng.random() < 0.03:
        return Blank(*(random_child(rng, depth) for _ in range(2)))
    cls = rng.choice(COMPONENTS if rng.random() < 0.3 else ELEMENTS)
    count = 0 if depth > 5 else rng.choice((0, 1, 1, 2, 4))
    children = [random_child(rng, depth) for _ in range(count)]
    attrs = random_attrs(rng)
    if rng.random() < 0.7:  # Most of the trees would be invalid otherwise
        attrs = {
            name: value
            for name, value in attrs.items()
            if not set(name) & set(' ">=/')
            and (name not in ("dataset", "attrs") or type(value) is dict)
            and (name != "classes" or type(value) is list)
        }
    element = cls(*children, **attrs)
    if rng.random() < 0.05:
        element.context["theme"] = DarkTheme()
    return element


def render(element: Any) -> str:
    """Render twice, because rendering can change the tree."""
    result = []
    for method in (element.to_html, element.to_html, element.to_string):
        try:
            result.append(method())
        except Exception as error:
            notes = getattr(error, "__notes__", [])
            result.append(f"{type(error).__name__}: {error} {notes}")
    return "\0".join(result)


def random_outputs(count: int) -> Iterator[str]:
    for seed in range(count):
        rng = random.Random(seed)  # noqa: S311
        try:
            tree = random_tree(rng)
        except Exception as error:
            yield f"{type(error).__name__}: {error}"
        else:
            yield render(tree)


def test_outputs() -> list[str]:
    """Run the test suite and record the HTML of what the tests render."""
    outputs: list[str] = []
    classes = [BaseElement, Blank, BaseComponent, ludic.html.style]
    originals = [vars(cls)["to_html"] for cls in classes]

    def patch(methods: list[Any]) -> None:
        for cls, method in zip(classes, methods, strict=True):
            cls.to_html = method  # type: ignore[method-assign]

    def record(original: Any) -> Any:
        def to_html(self: Any) -> Any:
            # Nested elements must be rendered as usual, without any patches.
            patch(originals)
            try:
                html = original(self)
            finally:
                patch(recorders)
            test = os.environ.get("PYTEST_CURRENT_TEST")
            outputs.append(f"{test}: {type(self).__name__}: {html}")
            return html

        return to_html

    recorders = [record(original) for original in originals]
    patch(recorders)
    ignored = (
        "tests/typing",
        "tests/test_mypy_plugin.py",
        # These use functions that other versions do not have.
        "tests/test_checks.py",
        "tests/test_code_checks.py",
        "tests/test_contexts.py",
        "tests/test_compiler.py",
        "tests/test_rendering.py",
    )
    args = ["-q", "-p", "no:cacheprovider", *(f"--ignore={path}" for path in ignored)]
    with contextlib.redirect_stdout(sys.stderr):
        code = pytest.main([*args, "tests"])
    return [f"The tests ended with {code!r}", *outputs]


def run_worker(kind: str, count: int) -> None:
    outputs = list(random_outputs(count)) if kind == "random" else test_outputs()
    json.dump([ludic.html.__file__, outputs], sys.stdout)


def start_worker(path: Path, kind: str, count: int) -> list[str]:
    process = subprocess.run(  # noqa: S603
        [
            *(sys.executable, "-P", "-m", "benchmarks.check_output"),
            *(str(path), "--worker", kind, "--count", str(count)),
        ],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join([str(path), str(ROOT)]),
            "PYTHONHASHSEED": "0",  # Some tests iterate over sets
        },
        stdout=subprocess.PIPE,
        check=True,
    )
    file, outputs = json.loads(process.stdout)
    assert Path(file).is_relative_to(path.resolve()), f"{file} is not in {path}"
    result: list[str] = outputs
    return result


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m benchmarks.check_output")
    parser.add_argument("other", type=Path)
    parser.add_argument("--count", type=int, default=20_000)
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        run_worker(args.worker, args.count)
        return

    for kind in ("random", "tests"):
        ours = start_worker(ROOT, kind, args.count)
        theirs = start_worker(args.other.resolve(), kind, args.count)
        for index, (our, their) in enumerate(zip(ours, theirs, strict=True)):
            if our != their:
                raise SystemExit(f"{kind} {index} differs:\n{our}\n\n{their}")
        size = sum(map(len, ours))
        print(f"{kind}: {len(ours):,} outputs with {size:,} characters are the same")


if __name__ == "__main__":
    main()
