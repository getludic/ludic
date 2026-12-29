# Examples

Most of the examples are reimplementations of samples from [htmx.org](https://htmx.org/examples/lazy-load/).

[`books.py`](books.py) is the app from the main README. It does not need the other files, so [uv](https://docs.astral.sh/uv/) can run it from its address:

```bash
uv run https://raw.githubusercontent.com/getludic/ludic/main/examples/books.py
```

## Documentation

The documentation for some of the examples can be found here:

* [https://getludic.dev/examples/](https://getludic.dev/examples/)

## Running

Make sure you are using Python 3.14+ and have Ludic installed with its web framework, which also brings Uvicorn:

```bash
pip install "ludic[full]"
```

The FastAPI example needs FastAPI as well:

```bash
pip install "ludic[full,fastapi]"
```

Now you can run any example with the following command (you must run the command from the root of the repository):

```bash
uvicorn examples.<name_of_example>:app --reload
```

Visit `http://127.0.0.1:8000` in your browser to see the example.
