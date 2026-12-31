"""Pictures of all pages in one look.

Run ``python -m looks.render label [--dark] [customer ...]``, or with ``plain`` for
no look. They are in ``build/looks/label/``, with 1440, 768 and 390 pixels: the first
screen and the whole page (``-full``, a long one also ``-full-2``), and
``sheet.png`` has all first screens. It prints what a look broke: what is wider
than the window, texts, icons and fields that are hard to see, arrows and scrollbars
for a light area on a dark one, a broken word of a name next to an empty place, a menu
in the bar that is not in one row with 1440 pixels or not in the middle, and a name
there with two lines that are as far apart as in a paragraph.

One Chrome with a tab for every page is controlled over a pipe. All files come from this
process, and nothing from the network. ``CHROME`` is the path of another Chrome.
"""

import argparse
import asyncio
import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from ludic.styles.themes import DarkTheme, LightTheme, Theme

from .brands import get_colors
from .pages import CUSTOMERS

CHROME = os.environ.get(
    "CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
)
# Chrome gets its pipes with fcntl, which Windows does not have
CAN_RUN = find_spec("fcntl") is not None and Path(CHROME).exists()
FLAGS = (
    *("--headless=new", "--remote-debugging-pipe", "--no-first-run"),
    *("--disable-extensions", "--disable-background-networking", "--disable-sync"),
    *("--disable-component-update", "--hide-scrollbars", "--force-color-profile=srgb"),
    *("--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"),
)
HOST = "http://looks.test/"
HTML = "text/html; charset=utf-8"
BUILD = Path(__file__).parent.parent / "build" / "looks"
SIZES = {1440: 900, 768: 1024, 390: 844}
HIGHEST = 12_000  # After 16,384 pixels, Chrome repeats the page from the top
CHECK = (Path(__file__).parent / "check.js").read_text("utf-8")


class Chrome:
    """One browser. ``files`` has everything that its pages can load."""

    def __init__(self, files: dict[str, tuple[str, bytes]]) -> None:
        self.files = files
        self.count = 0
        self.answers: dict[int, asyncio.Future[Any]] = {}
        self.loaded: dict[str, asyncio.Event] = {}

    async def __aenter__(self) -> Chrome:
        # Not at the top, because tests import this file on Windows too, and not in
        # use_pipes, because nothing should be imported between fork and exec
        from fcntl import F_DUPFD, fcntl

        BUILD.mkdir(parents=True, exist_ok=True)
        self.profile = tempfile.mkdtemp(prefix="chrome-", dir=BUILD)
        to_chrome, self.out = os.pipe()
        self.inp, from_chrome = os.pipe()

        def use_pipes() -> None:  # Chrome reads from 3 and writes to 4
            # Not os.dup, which could give 3 or 4 and lose it with the next line
            ends = [fcntl(x, F_DUPFD, 10) for x in (to_chrome, from_chrome)]
            os.dup2(ends[0], 3)
            os.dup2(ends[1], 4)

        self.process = subprocess.Popen(  # noqa: S603
            [CHROME, *FLAGS, f"--user-data-dir={self.profile}", "about:blank"],
            preexec_fn=use_pipes,
            close_fds=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.close(to_chrome)
        os.close(from_chrome)
        self.reader = asyncio.StreamReader(limit=1 << 28)
        await asyncio.get_running_loop().connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(self.reader),
            os.fdopen(self.inp, "rb"),
        )
        self.listener = asyncio.create_task(self.listen())
        return self

    async def __aexit__(self, *_: object) -> None:
        try:
            self.send("Browser.close")
            await asyncio.to_thread(self.process.wait, 10)
        except OSError, subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.listener.cancel()
        os.close(self.out)
        shutil.rmtree(self.profile, ignore_errors=True)

    def send(self, method: str, session: str | None = None, **params: Any) -> int:
        self.count += 1
        message = {"id": self.count, "method": method, "params": params}
        if session:
            message["sessionId"] = session
        data = json.dumps(message).encode() + b"\0"
        while data:
            data = data[os.write(self.out, data) :]
        return self.count

    async def call(self, method: str, session: str | None = None, **params: Any) -> Any:
        future = asyncio.get_running_loop().create_future()
        self.answers[self.send(method, session, **params)] = future
        answer = await asyncio.wait_for(future, 30)
        if "error" in answer:
            raise RuntimeError(f"{method}: {answer['error']}")
        return answer["result"]

    async def listen(self) -> None:
        while True:
            data = json.loads((await self.reader.readuntil(b"\0"))[:-1])
            if future := self.answers.pop(data.get("id", 0), None):
                if not future.done():
                    future.set_result(data)
            elif data.get("method") == "Fetch.requestPaused":
                self.answer(data["sessionId"], data["params"])
            elif data.get("method") == "Page.loadEventFired":
                self.loaded[data["sessionId"]].set()

    def answer(self, session: str, params: Any) -> None:
        name, id_ = params["request"]["url"].removeprefix(HOST), params["requestId"]
        if name not in self.files:
            reason = "ConnectionRefused"
            self.send("Fetch.failRequest", session, requestId=id_, errorReason=reason)
            return
        kind, content = self.files[name]
        self.send(
            "Fetch.fulfillRequest",
            session,
            requestId=id_,
            responseCode=200,
            responseHeaders=[{"name": "content-type", "value": kind}],
            body=base64.b64encode(content).decode(),
        )

    async def open_tab(self) -> str:
        target = await self.call(
            "Target.createTarget", url="about:blank", newWindow=True
        )
        answer = await self.call(
            "Target.attachToTarget", targetId=target["targetId"], flatten=True
        )
        session: str = answer["sessionId"]
        self.loaded[session] = asyncio.Event()
        await self.call("Page.enable", session)
        await self.call("Fetch.enable", session, patterns=[{"urlPattern": "*"}])
        return session

    async def show(self, session: str, name: str, width: int, height: int) -> None:
        await self.call(
            "Emulation.setDeviceMetricsOverride",
            session,
            width=width,
            height=height,
            deviceScaleFactor=1,
            mobile=width < 600,
        )
        self.loaded[session].clear()
        await self.call("Page.navigate", session, url=HOST + name)
        await asyncio.wait_for(self.loaded[session].wait(), 30)
        await self.run(session, "document.fonts.ready.then(() => 1)")

    async def run(self, session: str, code: str) -> Any:
        answer = await self.call(
            "Runtime.evaluate",
            session,
            expression=code,
            returnByValue=True,
            awaitPromise=True,
        )
        if "exceptionDetails" in answer:
            raise RuntimeError(answer["exceptionDetails"])
        return answer["result"].get("value")

    async def shoot(self, session: str, **more: Any) -> bytes:
        shot = await self.call("Page.captureScreenshot", session, format="png", **more)
        return base64.b64decode(shot["data"])

    async def shoot_whole(self, session: str, width: int) -> list[bytes]:
        """Get pictures of the whole page, more of them if it is very long."""
        high = await self.run(session, "document.documentElement.scrollHeight")
        pictures = []
        for y in range(0, high, HIGHEST):
            size = {"width": width, "height": min(HIGHEST, high - y), "scale": 1}
            clip = {"x": 0, "y": y, **size}
            pictures.append(
                await self.shoot(session, clip=clip, captureBeyondViewport=True)
            )
        return pictures


async def draw(chrome: Chrome, name: str, folder: Path) -> list[str]:
    """Make the pictures of one page and find what is wrong with it."""
    session = await chrome.open_tab()
    found: list[str] = []
    for width, height in SIZES.items():
        await chrome.show(session, name, width, height)
        first = await chrome.shoot(session)
        chrome.files[f"{name}-{width}.png"] = "image/png", first
        (folder / f"{name}-{width}.png").write_bytes(first)
        for i, part in enumerate(await chrome.shoot_whole(session, width), 1):
            end = f"-{i}" if i > 1 else ""
            (folder / f"{name}-{width}-full{end}.png").write_bytes(part)
        for problem in await chrome.run(session, f"({CHECK})({width})"):
            found.append(f"{name} {width}: {problem}")
    return found


async def draw_sheet(chrome: Chrome, names: list[str], look: str) -> bytes:
    items = "".join(
        f"<figure><figcaption>{name}</figcaption>"
        f"<img src='{HOST}{name}-1440.png' width=544 height=340>"
        f"<img src='{HOST}{name}-768.png' width=255 height=340>"
        f"<img src='{HOST}{name}-390.png' width=157 height=340></figure>"
        for name in names
    )
    css = (
        "body{margin:16px;font:16px sans-serif;background:#777;color:#fff;display:grid;"
        "grid-template-columns:repeat(2,1fr);gap:16px}figure{margin:0}"
        "img{margin-right:8px;vertical-align:top}figcaption{margin-bottom:4px}"
    )
    text = f"<!doctype html><title>{look}</title><style>{css}</style>{items}"
    chrome.files["sheet"] = HTML, text.encode()
    session = await chrome.open_tab()
    await chrome.show(session, "sheet", 2032, 900)
    return (await chrome.shoot_whole(session, 2032))[0]


def render(name: str, look: str, dark: bool) -> bytes:
    base: type[Theme] = DarkTheme if dark else LightTheme
    page = import_module(f"looks.pages.{name}").page()
    chosen: Any = None if look == "plain" else look
    theme = base(look=chosen, colors=get_colors(name))
    return str(theme.use(page).to_html()).encode()


async def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m looks.render")
    parser.add_argument("look", help="a look of a theme, or plain")
    parser.add_argument("customers", nargs="*", metavar="customer")
    parser.add_argument("--dark", action="store_true")
    args = parser.parse_args()
    known = [*CUSTOMERS, "everything"]
    if unknown := {*args.customers} - {*known}:
        parser.error(f"{', '.join(sorted(unknown))}: choose from {', '.join(known)}")

    start = time.perf_counter()
    names = args.customers or known
    folder = BUILD / (f"{args.look}-dark" if args.dark else args.look)
    folder.mkdir(parents=True, exist_ok=True)
    files = {name: (HTML, render(name, args.look, args.dark)) for name in names}
    async with Chrome(files) as chrome:
        found = await asyncio.gather(*(draw(chrome, name, folder) for name in names))
        if first := [name for name in names if name != "everything"]:
            sheet = await draw_sheet(chrome, first, args.look)
            (folder / "sheet.png").write_bytes(sheet)
    problems = [problem for page in found for problem in page]
    print(
        "\n".join(problems)
        or "Nothing is too wide or hard to see, and the bars are fine."
    )
    print(f"{folder.relative_to(Path.cwd())}, {time.perf_counter() - start:.1f} s")


if __name__ == "__main__":
    asyncio.run(main())
