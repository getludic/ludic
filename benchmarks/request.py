"""Measure what share of a request to a ``LudicApp`` rendering has.

The requests go directly to the ASGI application, so there is no network, server or
database in the times. In a real application, the share is lower than here.

    python -m benchmarks.request
"""

import asyncio
import gc
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter_ns
from typing import Any

from ludic.web import LudicApp
from ludic.web.responses import HTMLResponse

from .ludic_cases import CASES

ROUNDS = 3
BUDGET_NS = 200_000_000


async def request(app: LudicApp, path: str) -> bytes:
    """Send a GET request to the app and return the body of the response."""
    body = bytearray()

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Any) -> None:
        body.extend(message.get("body", b""))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"localhost")],
        "server": ("localhost", 80),
        "client": ("127.0.0.1", 1234),
    }
    await app(scope, receive, send)
    return bytes(body)


async def create_app() -> LudicApp:
    """Create an app with every page, both rendered and as a finished string."""
    app = LudicApp()

    async def add_routes(name: str) -> None:
        @app.get(f"/ludic/{name}")
        async def rendered() -> Any:
            return CASES[name]()

        # Rendered by the app, because only its pages link to the styles
        html = (await request(app, f"/ludic/{name}")).decode()

        @app.get(f"/static/{name}")
        async def static() -> HTMLResponse:
            return HTMLResponse(html)

    for name in CASES:
        await add_routes(name)
    return app


async def measure() -> dict[str, dict[str, float]]:
    """Get the best times of the requests in nanoseconds."""
    app = await create_app()
    result: dict[str, dict[str, float]] = {}
    for name in CASES:
        expected = await request(app, f"/static/{name}")
        assert await request(app, f"/ludic/{name}") == expected

        samples: dict[str, list[int]] = {"ludic": [], "static": []}
        end = perf_counter_ns() + BUDGET_NS
        gc.collect()
        while perf_counter_ns() < end:
            for kind, times in samples.items():
                start = perf_counter_ns()
                await request(app, f"/{kind}/{name}")
                times.append(perf_counter_ns() - start)
        result[name] = {kind: min(times) for kind, times in samples.items()}
        result[name]["median"] = statistics.median(samples["ludic"])
    return result


def main() -> None:
    if "--worker" in sys.argv:
        json.dump(asyncio.run(measure()), sys.stdout)
        return

    # With --baseline, another version of Ludic is measured too.
    versions = {"this version": Path(__file__).parent.parent}
    if "--baseline" in sys.argv:
        versions["baseline"] = Path(sys.argv[sys.argv.index("--baseline") + 1])

    results: dict[str, list[Any]] = {version: [] for version in versions}
    for _ in range(ROUNDS):
        for version, path in versions.items():
            root = str(Path(__file__).parent.parent)
            process = subprocess.run(  # noqa: S603
                [sys.executable, "-P", "-m", "benchmarks.request", "--worker"],
                env={**os.environ, "PYTHONPATH": os.pathsep.join([str(path), root])},
                stdout=subprocess.PIPE,
                check=True,
            )
            results[version].append(json.loads(process.stdout))

    print("| Page | Version | Request µs | Median µs | Without Ludic µs | Share |")
    print("|---|---|--:|--:|--:|--:|")
    for name in CASES:
        for version, rounds in results.items():
            total, median, static = (
                min(result[name][key] for result in rounds) / 1000
                for key in ("ludic", "median", "static")
            )
            print(
                f"| {name} | {version} | {total:,.0f} | {median:,.0f} | {static:,.0f} "
                f"| {1 - static / total:.0%} |"
            )


if __name__ == "__main__":
    main()
