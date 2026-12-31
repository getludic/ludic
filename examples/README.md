# Examples

Start with [`boats.py`](boats.py), a small app in one file. [uv](https://docs.astral.sh/uv/) runs it without a copy of the repository:

```bash
uv run https://raw.githubusercontent.com/getludic/ludic/main/examples/boats.py
```

Most of the others are the [examples from htmx.org](https://htmx.org/examples/) written with Ludic:

| Example | What it shows | Live |
|---|---|---|
| [`boats.py`](boats.py) | A page in a finished design, with prices that change with a form | |
| [`books.py`](books.py) | A table and a form that adds a row | |
| [`click_to_edit.py`](click_to_edit.py) | Edit a contact in its place | [Open](https://getludic.dev/examples/click-to-edit) |
| [`bulk_update.py`](bulk_update.py) | Change several rows at once with checkboxes | [Open](https://getludic.dev/examples/bulk-update) |
| [`click_to_load.py`](click_to_load.py) | A button that loads the next rows | [Open](https://getludic.dev/examples/click-to-load) |
| [`delete_row.py`](delete_row.py) | Delete a row after a confirmation | [Open](https://getludic.dev/examples/delete-row) |
| [`edit_row.py`](edit_row.py) | Edit one row of a table | [Open](https://getludic.dev/examples/edit-row) |
| [`lazy_loading.py`](lazy_loading.py) | Load a slow part after the page | [Open](https://getludic.dev/examples/lazy-loading) |
| [`inline_validation.py`](inline_validation.py) | Check a field before the form is sent | [Open](https://getludic.dev/examples/inline-validation) |
| [`infinite_scroll.py`](infinite_scroll.py) | Load more rows while you scroll | [Open](https://getludic.dev/examples/infinite-scroll) |
| [`active_search.py`](active_search.py) | Search while you type | |
| [`progress_bar.py`](progress_bar.py) | Show the progress of a job on the server | [Open](https://getludic.dev/examples/progress-bar) |
| [`value_select.py`](value_select.py) | A select that depends on another one | |
| [`browser_dialogs.py`](browser_dialogs.py) | Ask with the dialogs of the browser | |
| [`update_other_content.py`](update_other_content.py) | One response replaces a button and updates a text elsewhere | |
| [`fastapi_example.py`](fastapi_example.py) | The two selects in an app with FastAPI | [Open](https://getludic.dev/examples/cascading-selects) |
| [`chart.py`](chart.py) | A chart with bars and a line, drawn with SVG | |
| [`server_sent_events.py`](server_sent_events.py) | The server updates an open page | |

## Run One of Them

Clone the repository and run this in its root, with the name of any example:

```bash
uv run --extra full --extra fastapi uvicorn examples.click_to_edit:app
```

Then open http://127.0.0.1:8000. Without uv, you need Python 3.14 or newer:

```bash
pip install ".[full,fastapi]"
uvicorn examples.click_to_edit:app
```
