"""Measure rendering in Ludic and in other libraries, see README.md."""

import argparse
import gc
import json
import os
import statistics
import subprocess
import sys
import tracemalloc
import warnings
from collections.abc import Callable, Iterable
from html.parser import HTMLParser
from importlib import import_module
from pathlib import Path
from time import perf_counter_ns
from typing import Any

ROOT = Path(__file__).parent.parent
LIBRARIES = (
    "handwritten",
    "jinja2",
    "minijinja",
    "django",
    "simple_html",
    "htpy",
    "fasthtml",
    "tdom",
)
CASES = ("fragment", "form", "table", "cards", "catalog", "text", "page")
PHASES = ("build", "render", "total")
MIN_SAMPLE_NS = 1_000_000

type Samples = dict[str, dict[str, list[float]]]
"""Nanoseconds per page for each case and phase."""


class _Normalizer(HTMLParser):
    """Parses HTML to a list of tags and texts that does not depend on the syntax."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.nodes: list[Any] = []
        self._text = ""

    def _flush(self) -> None:
        if text := " ".join(self._text.split()):
            self.nodes.append(text)
        self._text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._flush()
        # <input required>, required="" and required="required" are the same.
        self.nodes.append((tag, sorted((name, value or name) for name, value in attrs)))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)  # <input /> is the same as <input>

    def handle_endtag(self, tag: str) -> None:
        self._flush()
        self.nodes.append(f"/{tag}")

    def handle_data(self, data: str) -> None:
        self._text += data


def normalize(html: str) -> list[Any]:
    """Parse HTML so that it can be compared, without white space between tags."""
    parser = _Normalizer()
    parser.feed(html)
    parser.close()
    return parser.nodes


def _to_html(element: Any) -> str:
    html: str = element.to_html()
    return html


def compile_cases(cases: dict[str, Any]) -> dict[str, float]:
    """Compile the functions in place and get the time in milliseconds for each."""
    compiled = import_module("ludic").compiled
    # The first attribute loads the names of all attributes, also without the decorator.
    import_module("ludic.html").div(id="a").to_html()
    times = {}
    with warnings.catch_warnings():
        # Pages made only of the components in the catalog cannot be compiled.
        warnings.simplefilter("ignore")
        for name, build in cases.items():
            start = perf_counter_ns()
            compiled(build)
            times[name] = (perf_counter_ns() - start) / 1_000_000
    return times


def load_cases(variant: str) -> dict[str, Any]:
    """Get the cases of Ludic or another library as pairs (build, render)."""
    if variant in ("ludic", "compiled", "baseline"):
        elements = import_module("benchmarks.ludic_cases").CASES
        if variant == "compiled":
            compile_cases(elements)
        return {name: (build, _to_html) for name, build in elements.items()}
    if variant in ("jinja2", "minijinja", "django"):
        templates = import_module("benchmarks.libraries.templates")
        return dict(getattr(templates, f"{variant}_cases")())
    return dict(import_module(f"benchmarks.libraries.{variant}").CASES)


def _time(function: Callable[[Any], Any], items: Iterable[Any]) -> int:
    start = perf_counter_ns()
    for item in items:
        function(item)
    return perf_counter_ns() - start


def measure(
    build: Callable[[], Any], render: Callable[[Any], str], budget_ns: int
) -> dict[str, list[float]]:
    """Measure the phases in many short runs."""

    def build_only(_: Any) -> None:
        build()

    def build_and_render(_: Any) -> None:
        render(build())

    count = 1
    while _time(build_and_render, range(count)) < MIN_SAMPLE_NS:
        count *= 2

    samples: dict[str, list[float]] = {phase: [] for phase in PHASES}
    end = perf_counter_ns() + budget_ns
    while perf_counter_ns() < end or len(samples["total"]) < 5:
        gc.collect()
        samples["build"].append(_time(build_only, range(count)) / count)
        # Rendering can change the tree, so every tree is rendered only once.
        trees = [build() for _ in range(count)]
        samples["render"].append(_time(render, trees) / count)
        del trees
        samples["total"].append(_time(build_and_render, range(count)) / count)
    return samples


def measure_memory(
    build: Callable[[], Any], render: Callable[[Any], str]
) -> tuple[int, int]:
    """Get the size of the tree and the peak of building and rendering, in bytes."""
    render(build())  # Fill the caches
    gc.collect()
    tracemalloc.start()
    tree = build()
    size = tracemalloc.get_traced_memory()[0]
    render(tree)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return size, peak


def run_worker(variant: str, names: list[str], budget_ns: int) -> None:
    """Measure one variant and print the results for the main process."""
    cases = load_cases(variant)
    result = {}
    for name in names:
        build, render = cases[name]
        result[name] = {
            "html": render(build()),
            "samples": measure(build, render, budget_ns),
            "memory": measure_memory(build, render),
        }
    json.dump(result, sys.stdout)


def start_worker(
    variant: str, names: list[str], budget_ms: float, baseline: Path | None
) -> dict[str, Any] | None:
    """Run a worker, ``None`` means that the library is not installed."""
    ludic_path = baseline if variant == "baseline" and baseline else ROOT
    args = ["--worker", variant, "--budget", str(budget_ms), "--cases", *names]
    process = subprocess.run(  # noqa: S603
        # Without -P, the current directory would go before the baseline.
        [sys.executable, "-P", "-m", "benchmarks", *args],
        env={**os.environ, "PYTHONPATH": os.pathsep.join([str(ludic_path), str(ROOT)])},
        capture_output=True,
        text=True,
    )
    if process.returncode:
        # The baseline must not be skipped, only the other libraries are optional.
        if variant in LIBRARIES and "ModuleNotFoundError" in process.stderr:
            return None
        raise RuntimeError(process.stderr)
    result: dict[str, Any] = json.loads(process.stdout)
    return result


def check_same_content(results: dict[str, Any]) -> None:
    """Check that all variants render the same page."""
    for name, expected in results["ludic"].items():
        nodes = normalize(expected["html"])
        for variant, cases in results.items():
            html = cases[name]["html"]
            if variant in ("compiled", "baseline"):
                same = html == expected["html"]
            else:
                same = normalize(html) == nodes
            if not same:
                raise SystemExit(f"{variant} renders something else in {name!r}")


def print_report(samples: dict[str, Samples], memory: dict[str, Any]) -> None:
    """Print a Markdown table for each case."""
    print("Times are the best of many runs in µs, memory is in KiB.")
    print("The spread is how much slower the median is than the best run.")
    for name in samples["ludic"]:
        print(f"\n### {name}\n")
        print(
            "| Variant | Build | Render | Together | Spread | Time vs. Ludic "
            "| Tree | Peak |\n|---|--:|--:|--:|--:|--:|--:|--:|"
        )
        reference = min(samples["ludic"][name]["total"])
        for variant, cases in samples.items():
            build, render, total = (min(cases[name][phase]) for phase in PHASES)
            spread = statistics.median(cases[name]["total"]) / total - 1
            tree, peak = memory[variant][name]
            print(
                f"| {variant} | {build / 1000:,.1f} | {render / 1000:,.1f} "
                f"| {total / 1000:,.1f} | +{spread:.0%} | {total / reference:.2f}x "
                f"| {tree / 1024:,.1f} | {peak / 1024:,.1f} |"
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m benchmarks", description=__doc__)
    parser.add_argument(
        "--baseline",
        type=Path,
        help="a directory with another version of the package ludic to compare with",
    )
    parser.add_argument(
        "--libraries",
        nargs="*",
        choices=LIBRARIES,
        default=LIBRARIES,
        help="the libraries to compare with, all installed ones by default",
    )
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument(
        "--budget", type=float, default=150, help="milliseconds per case and round"
    )
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.worker:
        run_worker(args.worker, args.cases, int(args.budget * 1_000_000))
        return

    baseline = ["baseline"] if args.baseline else []
    variants = ["ludic", "compiled", *baseline, *args.libraries]
    samples: dict[str, Samples] = {}
    memory: dict[str, Any] = {}
    for _ in range(args.rounds):
        # The variants take turns, so that a busy moment does not hit only one.
        results = {}
        for variant in variants:
            result = start_worker(variant, args.cases, args.budget, args.baseline)
            if result is not None:
                results[variant] = result
        check_same_content(results)
        for variant, cases in results.items():
            for name, case in cases.items():
                phases = samples.setdefault(variant, {}).setdefault(
                    name, {phase: [] for phase in PHASES}
                )
                for phase, values in case["samples"].items():
                    phases[phase] += values
                memory.setdefault(variant, {})[name] = case["memory"]

    print_report(samples, memory)
    elements = import_module("benchmarks.ludic_cases").CASES
    times = compile_cases({name: elements[name] for name in args.cases})
    print("\nThe decorator takes when the program starts:")
    print(", ".join(f"{name} {time:.1f} ms" for name, time in times.items()))
    if missing := [variant for variant in variants if variant not in samples]:
        print(f"\nNot installed: {', '.join(missing)}")


if __name__ == "__main__":
    main()
