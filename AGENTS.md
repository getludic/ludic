# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Ludic is a Python framework for building HTML pages with a typed, React-like component model designed to pair with htmx. v1.x targets Python 3.14+ and uses **t-strings** (PEP 750 template strings) rather than f-strings for templating — code mixing HTML elements with interpolated text is written `t"Hello {b('World')}"`, not `f"..."`.

## Requirements

Python **3.14+** is mandatory for the 1.x stream (t-string support). The legacy 0.5.x line on Python 3.12/3.13 uses f-strings — do not mix that style into v1.x code.

## Release streams and backporting

The project maintains two parallel streams on GitHub:

- **1.x** — Python 3.14+, uses t-strings. Lives on the `main` branch.
- **0.5.x** — Python 3.12+ (3.12/3.13), uses f-strings + `FormatContext`. Lives on the `v0.5` branch.

Contributors send changes only to `main` (see `CONTRIBUTING.md`), and the maintainers **backport them to the `v0.5` branch**. The backport must translate any `t"..."` templates back to the f-string style used in 0.5.x. Bug fixes and non–t-string-specific features should land in both streams; features that depend on Python 3.14 (t-strings, newer typing) are 1.x-only.

## Common commands

Prefer `uv` for running commands in this repo. Set the environment up once, with Python 3.14 and all extras. The project is editable in it:

```bash
uv sync --python 3.14 --extra test
```

Then run the commands below with `uv run`, such as `uv run pytest`. Without `uv`, install it with Python 3.14:

```bash
python -m pip install -e ".[test]"
```

Or use the Hatch env (uses Python 3.14, installs `dev`, `full`, `django`, `test`):

```bash
hatch shell
```

Run tests / single test / coverage:

```bash
pytest
pytest tests/test_components.py::test_name
pytest --cov=ludic
```

Lint and type-check:

```bash
ruff check .
ruff format .
mypy ludic   # uses the in-tree plugin at ludic/mypy_plugin.py
ty check     # the whole project, configured in pyproject.toml
```

Pre-commit hooks are expected before submitting. They also have `ruff`, which is not in the extras:

```bash
uv pip install pre-commit
uv run pre-commit install
```

The documentation is in [getludic/web](https://github.com/getludic/web). `docs/`, `overrides/` and `mkdocs.yaml` only lead the old addresses there, so do not add pages to them.

## Architecture

The library is organized around a single rendering pipeline; understanding these layers is necessary to make non-trivial changes.

### Core rendering layer (`ludic/`)

- `base.py` — `BaseElement`, the metaclass-driven root of every node. Its `__init__` walks `*children`, detects t-string `Template` instances and lists, and replaces them with their parts and items via `expand` from `format.py`. `to_html()` produces the final HTML string: the functions in `WRITERS` write the whole tree to one list, which is joined once. They are found by the method `to_html` of the class, so a class with its own `to_html` is always respected. An `__init__` that only passes its arguments on calls `_init_element(children, attrs)` instead of `super().__init__`, which would copy them.
- `format.py` — t-string processing (conversions and format specs give plain escaped text, nested t-strings are flattened), attribute formatting (key aliasing, style dicts, class lists), HTML escaping, and the trusted/untrusted content boundary. Most security-relevant logic lives here.
- `contexts.py` — values of t-strings in JavaScript, JSON and CSS, of dictionaries with styles, and addresses with a script. The rule: a value is only data, and only what the developer wrote or marked is code. Read its docstring before changing it. In a text, only letters, digits and spaces are written as they are, and in JavaScript no spaces after a place where the reader had to guess. So a value stays harmless even if its place is recognized wrongly. Keep that property, and in the lists of names, let unknown mean code. The tests run without a browser, so check changes in a real one too.
- `compiler.py` — the opt-in decorator `compiled`, which rewrites the source of a function so that constant HTML is written only once. It must never render different HTML: only constants in the source are remembered, and unclear calls stay as they are. After changes there or in `format.py` and `base.py`, run `RANDOM_SOURCES=20000 pytest tests/test_compiler.py -k random`.
- `checks.py` — warnings about unknown attributes during development. When they are on, `BaseElement._init_element` is replaced; when off, nothing of it runs. A false alarm is worse than a missing one: if the attributes of a class are not known for sure, it stays silent. Functions with `compiled` are checked in their source. All warnings inherit from `LudicWarning`. `page_checks.py` checks whole pages, `child_checks.py` the children of elements, `value_checks.py` the values of inputs, `style_checks.py` the styles, and `code_checks.py` the values in JavaScript and CSS. The last two read the same dictionaries: one mistake must give one warning.
- `elements.py` — generic `Element` / `ElementStrict` / `Blank` wrappers used to build the typed HTML element classes.
- `html.py` — concrete HTML element classes (`div`, `a`, `html`, `head`, `body`, ...). Element-specific child/attribute typing is declared here and enforced by mypy via the plugin.
- `attrs.py` — `Attrs`, `GlobalAttrs`, `NoAttrs`, and per-element TypedDicts describing allowed HTML attributes. The fields are declared in a private form, `_GlobalAttrs[T, N]`, where every optional one ends with `| N` (`N: Literal[None]`, see its docstring). The `__init__` of elements and catalog components takes `_GlobalAttrs[AttrText, None]`, so it accepts t-strings and `None`, which means the same as a missing attribute. For a TypedDict such as `CSSProperties`, write `_OrNone[CSSProperties, N]`, which keeps mypy fast. Applications use the other two, without `None`: `GlobalAttrsOf[T]` and the plain `GlobalAttrs`, where the texts are `str`, so `self.attrs["id"]` stays `str` for the code that reads it. A catalog component must treat `None` like a missing attribute, so do not use a default of `get()` or `setdefault()` (`tests/typing/test_none_attributes.py`). The children of elements are `Nested[AnyChildren | None]`. `None` stays in `self.children`, so generated `__init__` methods do not accept it. `_load_attrs_names` in `format.py` does not read the `Alias` of a new attribute, because that would slow the import down, but a test compares them. Do not make the plain names generic with a default: ty then reports every TypedDict that inherits from them. Use `T` only for texts that the code never handles as `str` (`tests/typing/test_tstring_attributes.py` renders them all), so not in lists, which are invariant.
- `components.py` — `Component[TChildren, TAttrs]`, `ComponentStrict[*TChildrenArgs, TAttrs]`, `Block`, `Inline`. Subclasses implement `render()` and may declare `classes` and `styles`. A global `COMPONENT_REGISTRY` collects every subclass at definition time (used by the style collector).
- `annotations.py` — reads the metadata in annotations such as `NotRequired[Annotated[...]]`, for the forms and tables of the catalog and for `web/parsers.py`. It must not import Starlette.
- `types.py`, `utils.py` — the generic type aliases (`AnyChildren`, `TAttrs`, etc.) and reflection helpers used by both the runtime and the mypy plugin.
- `mypy_plugin.py` — declared in `pyproject.toml` as `plugins = "ludic/mypy_plugin.py"`. It synthesizes `__init__` signatures for every subclass of `Element` / `ElementStrict` (so also `Component`, `ComponentStrict` and `web.endpoints.Endpoint`), direct or through other generic bases, so that children and attrs are type-checked at call sites. Classes that define or inherit a hand-written `__init__` keep it. It also reports a plain mapping unpacked with `**` into an element once, where mypy reports it for every attribute. Changes to component generics typically require touching this plugin.

### Styling (`ludic/styles/`)

`Theme`, `get_default_theme`, style collection (`collect.py`), and Pygments-based syntax highlighting (`highlight.py`). `linked.py` decides whether a page of `LudicApp` links to the styles: only if every process with the same code can make them by itself, so read its docstring before changing it. Components read the theme via `self.theme`, which falls back to the default when no theme is set in the context dict propagated down the tree by `_format_children`.

### Component catalog (`ludic/catalog/`)

Higher-level, opinionated components (layouts, forms, tables, navigation, typography, ...) built on top of the core. Treat this as reference implementations and as the main consumer of the public API — when changing core types, run the catalog and its tests to catch fallout.

`looks.py` has the values that components share with plain elements, so that a plain `table` in an `HtmlPage` looks like `Table`. Change a value there and both change. `get_plain_elements` makes the rules, which have no specificity (`:where`), so everything else wins. They apply also inside of components, so an element without a class in a component gets them too. When `style_plain_elements` is off, the CSS must stay as it was without them. `tests/styles/test_plain_elements.py` checks this. `:where` cannot contain pseudo-elements: browsers skip such a rule without a word. Never write `X:has(...) > *` or `:has` inside of `:not(X:has(...))`: for every child, browsers read all children of X again, so a list of 3,000 elements takes seconds with every change by htmx. Put `:has` to the element that gets the style, or let the parent set a variable. A test checks it, but measure a long list in Chrome and WebKit too. `styles/own_layouts.py` finds `display: flex` and `grid` in the styles of an application, because the space between plain elements must not be added to its `gap`. The selectors go into the rule `OWN_LAYOUTS` of `looks.py`, whose place matters: only the rules after it can still set a margin there. `styles/tailwind.py` puts all styles that `Head` loads in the layer `components` of Tailwind 4, only on pages with Tailwind: elsewhere, any reset of an application outside of a layer would win over them.

### Web integration (`ludic/web/`)

Thin Starlette wrapper: `LudicApp`, `routing`, `endpoints` (the attributes of an `Endpoint` are checked by the mypy plugin like those of a component), `responses`, `parsers`, `requests`, `datastructures`. `addresses.py` finds the path of a handler by its identity, never by its name, because two modules can have a function of the same name. It also quotes the parameters of paths, once for the routes of all libraries. What a handler can return is decided once, for `LudicApp`, endpoints and FastAPI, by `call_handler`, `get_element` and `get_empty_response` in `responses.py`; `create_response` puts them together for handlers of requests and of exceptions. The result of `to_html()` (`RenderedHTML`) is HTML there and in `LudicResponse`, but not inside of a list. For a content type of JavaScript, JSON or CSS, `format_source` in `format.py` writes the t-string, also for Django. The type must be known when the response is created: browsers run a script also with the type of HTML. So `LudicResponse` for Starlette sends a t-string with another type with `nosniff`. The one for Django and `Blank` do not, because finished applications could notice it. FastAPI also reads the return type, because there an empty list is JSON and `None` is `null` unless the type says HTML or the request is from htmx. The routes of FastAPI are private classes there, so test a change with an old version too: `--with "fastapi==0.121.0"`. Optional — the core has no Starlette dependency.

### Framework contrib (`ludic/contrib/`)

`django/` and `fastapi/` integrations. Each is gated behind its own optional extra in `pyproject.toml` (`[django]`, `[fastapi]`).

`cem.py` is an experimental command that generates typed elements from a Custom Elements Manifest. It uses only the standard library. The manifest is untrusted, so nothing from it may get into the generated code outside of docstrings unless it matches a strict pattern.

### Examples (`examples/`)

Each file is a runnable htmx pattern (click-to-edit, infinite scroll, lazy loading, FastAPI integration, ...). `tests/test_examples.py` imports and exercises these, so breaking an example breaks CI.

### Benchmarks (`benchmarks/`)

`python -m benchmarks` compares rendering with other libraries or, with `--baseline`, with another version of Ludic. After every change of the rendering, run `python -m benchmarks.check_output <checkout of main>`, which checks that both versions render the same HTML. See `benchmarks/README.md`.

## Conventions worth knowing

- Ruff config in `pyproject.toml` selects bandit (`S`), bugbear (`B`), pyupgrade (`UP`), pydocstyle D2, and complexity (`C901`); target is `py314`. `ludic` is treated as first-party and `examples` as third-party for isort.
- mypy runs in `strict` mode with `disallow_subclassing_any = false`. Do not turn error codes off for the whole project: people copy `examples/` and the skills into projects with the default config, so both must pass there without errors (`tests/test_skills.py` checks the skills). The plugin is load-bearing — running mypy without it will produce false positives on every component.
- ty checks the whole project too. It has no plugins, so `Element.__init__` takes `**attrs: Any` and ty checks the attributes of a component only if it defines `__init__` with `Unpack`. Every element and catalog component must define it; `tests/typing/test_signatures.py` compares it with the declared children and attributes. Do not close the TypedDicts in `ludic.attrs`: users extend them and pass the result to elements. Use separate comments for the two: `# type: ignore[arg-type]  # ty: ignore[invalid-argument-type]`. `tests/typing/` holds user code that both checkers must accept (`valid.py`) or report (`invalid.py`).
- `skills/ludic/SKILL.md` is read by coding agents for every task, so it has at most 13,000 bytes. It describes only the current version and leaves out what the library reports by itself. Special topics go to `references/`, and what is different in older versions to `references/old-versions.md`. The plugin is installed from `main`, so a change that describes unreleased features waits for the release.
- Tests live under `tests/` and mirror the package layout. `tests/test_examples.py` covers `examples/`. Coverage paths remap `examples/` onto `ludic/` (see `[tool.coverage.paths]`).
- `README.md` is for the first minute of a new visitor: what Ludic is, one app, how to install it, and links. Do not add a new feature or an option there. Describe it on the website (`getludic/web`) and in the notes of the release, and change the README only when one of its sentences stops being true.
- `.github/check_readme.py` runs the first command of the README as a new user would and sends the form of the page. Start it on Linux, Windows and macOS with `gh workflow run readme.yaml`. It reads the command and the form, so it also works for another example with a form for htmx.
- `tests/test_readme.py` checks the README. The function `index` next to the picture is a copy of the one in `examples/books.py`. To make the picture `docs/assets/books.png` again, run that app, open it in a window of 400 × 552 px with the scale 2, add a border of 1 px `#c8ccd1` inside of the window, and take a screenshot. Then check how the README looks on GitHub, also in the dark mode and on a phone.
- The version is derived from VCS via `hatch-vcs` and written to `_version.py` at build time — do not edit `_version.py` by hand.
