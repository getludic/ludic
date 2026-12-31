"""Check that the first command of the README works for a new user.

It runs the command, loads the page and sends its form. Start it on three systems with
``gh workflow run readme.yaml``, or here with ``python .github/check_readme.py``. The
path of another README can be the argument.
"""

import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from html.parser import HTMLParser
from io import TextIOWrapper
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

README = Path(__file__).parent.parent / "README.md"
START_LIMIT = 120  # seconds, uv also downloads Python and the dependencies
TYPED = {"text": "Žofie & <Karel>", "number": "1931"}


class CheckError(Exception):
    pass


class Page(HTMLParser):
    """The texts of a page and its first form."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.texts: set[str] = set()
        self.form: dict[str, str | None] = {}
        self.inputs: list[dict[str, str | None]] = []
        self.open_tag = ""
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.open_tag = tag
        if tag == "form" and not self.form:
            self.form = dict(attrs)
        elif tag == "input" and self.form:
            self.inputs.append(dict(attrs))

    def handle_data(self, data: str) -> None:
        if self.open_tag not in ("script", "style") and data.strip():
            self.texts.add(data.strip())

    def fill_form(self) -> dict[str, str]:
        """Type into the fields and choose another option than the selected one."""
        values: dict[str, str] = {}
        for field in self.inputs:
            name, type = field.get("name"), field.get("type") or "text"
            if name and type in TYPED:
                values[name] = TYPED[type]
            elif name and type == "radio" and "checked" not in field:
                values.setdefault(name, field.get("value") or "on")
        return values


def find(pattern: str, text: str, what: str) -> str:
    if match := re.search(pattern, text, re.MULTILINE):
        return match[0].strip()
    raise CheckError(f"The README has no {what}")


def load(url: str, data: str | None = None, *, htmx: bool = False) -> Page:
    headers = {"HX-Request": "true"} if htmx else {}
    request = Request(url, data.encode() if data else None, headers)  # noqa: S310
    # Without the proxy of the system, the server is on this computer
    with build_opener(ProxyHandler({})).open(request, timeout=10) as response:
        return Page(response.read().decode())


def is_open(url: str) -> bool:
    address = urlsplit(url)
    with socket.socket() as connection:
        connection.settimeout(1)
        return connection.connect_ex((address.hostname, address.port)) == 0


def wait_for_page(url: str, server: subprocess.Popen[bytes]) -> Page:
    end = time.monotonic() + START_LIMIT
    while time.monotonic() < end:
        if server.poll() is not None:
            raise CheckError(
                f"The command ended with the code {server.returncode} instead of "
                "running the server, see its output above"
            )
        try:
            return load(url)
        except HTTPError:
            raise
        except OSError:
            time.sleep(0.5)
    raise CheckError(f"Nothing answered at {url} in {START_LIMIT} seconds")


def send_form(url: str, page: Page) -> None:
    values = page.fill_form()
    verb = next((verb for verb in ("post", "get") if f"hx-{verb}" in page.form), None)
    if not verb or not values:
        raise CheckError("The page has no form for htmx with fields that we can fill")

    address = urljoin(url, page.form[f"hx-{verb}"] or "").removesuffix("?")
    data = urlencode(values)
    print(f"Sending {values} with {verb.upper()} to {address}", flush=True)
    if verb == "post":
        answer = load(address, data, htmx=True)
    else:
        # The values stay in the address of the page
        url = f"{address}{'&' if '?' in address else '?'}{data}"
        answer = load(url, htmx=True)

    new = answer.texts - page.texts
    typed = {value for value in values.values() if value in TYPED.values()}
    if not new or not typed <= new:
        raise CheckError(f"The answer has nothing new or not what we sent: {new}")
    if missing := new - load(url).texts:
        raise CheckError(f"The page loaded again does not have {missing}")
    print(f"New in the answer and on the page loaded again: {new}")


def stop(server: subprocess.Popen[bytes], url: str) -> None:
    """Stop the command with its child processes, uv starts Python as one."""
    if sys.platform == "win32":
        command = ["taskkill", "/F", "/T", "/PID", str(server.pid)]
        subprocess.run(command, capture_output=True)  # noqa: S603
        server.wait(10)
    else:
        for number in (signal.SIGTERM, signal.SIGKILL):
            # The second one is for what the first one did not stop
            with suppress(OSError, subprocess.TimeoutExpired):
                os.killpg(server.pid, number)
                server.wait(10)
    for _ in range(20):
        if not is_open(url):
            return
        time.sleep(0.5)
    raise CheckError(f"The server still runs at {url}")


def check(readme: Path) -> None:
    text = readme.read_text("utf-8")
    command = find(r"^uv run https://.*$", text, "line 'uv run https://...'")
    url = find(r"http://127\.0\.0\.1:\d+", text, "address http://127.0.0.1:...")
    if is_open(url):
        raise CheckError(f"Another program already runs at {url}, stop it first")

    # On Windows, a file can stay locked for a moment after its process ends
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        folder, output = Path(directory, "empty"), Path(directory, "output.txt")
        folder.mkdir()
        # A new user has no environment, no settings, no Python and an empty cache. With
        # an old one, uv would not even look for newer versions of the dependencies.
        ours = ("UV_", "PYTHON", "VIRTUAL_ENV")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(ours)}
        env["UV_CACHE_DIR"] = str(Path(directory, "cache"))
        env["UV_PYTHON_INSTALL_DIR"] = str(Path(directory, "python"))
        env["UV_PYTHON_PREFERENCE"] = "only-managed"

        print(f"$ {command}", flush=True)
        start = time.monotonic()
        with output.open("wb") as file:
            server = subprocess.Popen(  # noqa: S603
                shlex.split(command),
                cwd=folder,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=file,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        try:
            try:
                page = wait_for_page(url, server)
                print(f"The page is there after {time.monotonic() - start:.0f} seconds")
                send_form(url, page)
            finally:
                stop(server, url)
        finally:
            print("--- Output of the command ---")
            print(output.read_text("utf-8", errors="replace"))
            print("-----------------------------", flush=True)


if __name__ == "__main__":
    # The console of Windows does not have all characters
    if isinstance(sys.stdout, TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")
    try:
        check(Path(sys.argv[1]) if len(sys.argv) > 1 else README)
    except (CheckError, OSError) as error:
        sys.exit(f"FAILED: {error}")
    print("The command of the README works")
