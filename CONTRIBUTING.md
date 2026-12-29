# Contributing

Thank you for your help! This page is all you need for a first pull request.

## Set Up

Fork the repository, clone your fork and run this in it. [uv](https://docs.astral.sh/uv/) also installs Python 3.14 if you do not have it:

```bash
uv sync --python 3.14 --extra test
uv pip install pre-commit
uv run pre-commit install
```

Then you can run:

```bash
uv run pytest                          # all tests, less than a minute
uv run pytest tests/test_examples.py   # one file
uv run mypy ludic                      # types
uv run pre-commit run --all-files      # everything else that GitHub checks
```

Without uv, you need Python 3.14. After this, use the commands above without `uv run`:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -e ".[test]" pre-commit
pre-commit install
```

The hooks run with every commit. They also check its message, which starts with a type: `fix: Escape the title`, `feat: ...`, `docs: ...`.

## Send a Change

- **Branch:** send it to `main`, which is Ludic 1.x for Python 3.14 and newer. The branch `v0.5` is for Python 3.12 and 3.13, and we bring fixes there ourselves.
- **Size:** a fix or a small feature with a test, and only one thing in a pull request. Say what it changes and why.
- **Ask first** in an [issue](https://github.com/getludic/ludic/issues) or in [Discussions](https://github.com/getludic/ludic/discussions) if the change is larger or needs a new dependency.
- **No idea yet?** Look at the [good first issues](https://github.com/getludic/ludic/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22).

## Add an Example

An example is one file in [`examples/`](examples) with `app = LudicApp(debug=True)`. The tests find it by themselves, open its first page and the addresses it links to, and fail if Ludic warns about something. Add a test of what the example does to `tests/test_examples.py`.

## Improve the Documentation

The documentation is on [getludic.dev](https://getludic.dev/docs/), and its source is in [getludic/web](https://github.com/getludic/web). The README there says how to run it. The folder `docs/` here only leads old addresses to the new ones.

## Report a Security Problem

Please do not open an issue or a pull request for it. [SECURITY.md](SECURITY.md) says how to report it privately.
