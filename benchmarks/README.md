# Benchmarks

The benchmarks render the same seven pages with Ludic and with other libraries. Every run
parses the HTML of all variants and stops if the content is not the same.

| Case | Page |
|---|---|
| `fragment` | a small htmx fragment with a button |
| `form` | a page with a form with 10 fields and 20 options |
| `table` | a table with 1,000 rows, 6 columns, a link and a button in each row |
| `cards` | the same 20 cards as in `catalog`, written with plain elements |
| `catalog` | 20 cards with components from the catalog nested in each other |
| `text` | 50 paragraphs written as t-strings |
| `page` | `HtmlPage` with little content and all styles of the catalog |

## Compare with other libraries

```bash
uv run --python 3.14 --with ".[full,test]" \
    --with jinja2,minijinja,django,htpy,python-fasthtml,simple-html,tdom \
    python -m benchmarks
```

The other libraries are optional, the ones which are not installed are skipped.
`--cases table form` runs only some of the pages, `--rounds` and `--budget` set how long
the benchmark takes.

- *Build* creates the tree of elements, *render* turns it into a string, and *together*
  measures both at once. Templates have no tree, so they only render.
- Times are the best of many short runs, because other programs can only make a run
  slower. The variants take turns in processes of their own.
- `handwritten` puts values escaped with MarkupSafe into f-strings by hand. Nobody should
  write pages like this, but it shows how much of the time is not needed for the result.
- `compiled` is Ludic with the decorator `compiled` on the same functions. The pages made
  only of components stay as they are. The time that the decorator takes when the program
  starts is printed at the end.
- `django` is Django's own template engine with the same templates as Jinja2, except for
  the filter that formats prices. The templates are loaded and compiled before the
  measurement, autoescape is on, and `DEBUG` is off. `USE_I18N` is off too, because the
  other libraries do not localize numbers. It is on in new projects, which makes pages
  with many numbers slower. Django is configured only in the process that measures it.
- `tdom` renders t-strings with the function `html`. Its templates are indented as in its
  documentation, and the white space is a part of what it renders. Parsed templates stay
  in its cache, which is filled before the measurement. *Build* only creates the t-strings:
  components are called when the page renders, so compare the time *together*. Only
  `catalog` uses a component, `cards` calls the same function directly.
- *Tree* is the memory of the elements, *peak* also includes rendering.

## Compare with another version of Ludic

```bash
git worktree add ../ludic-main origin/main
python -m benchmarks --libraries --baseline ../ludic-main
python -m benchmarks.check_output ../ludic-main
```

`check_output` checks that both versions render exactly the same HTML. It renders random
trees with hostile values, runs the whole test suite with both versions and compares the
HTML of everything that the tests render, including the examples and the catalog. Run it
with every change of the rendering.

## The share of rendering in a request

```bash
python -m benchmarks.request
```

It sends requests to a `LudicApp` without any network, server or database, and compares
them with requests for the same HTML that is already rendered. A faster render makes
a real request faster only by the share that rendering has in it.
