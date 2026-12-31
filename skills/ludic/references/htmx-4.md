# htmx 4

`Body(..., htmx_version="4.0.2")` loads htmx 4. Without a version, `Body(htmx_enabled=True)` loads htmx 2. The same components work with both, also `hx_on_click` and `Form(..., refresh=[...])`. In tests and with `LudicApp(debug=True)`, a warning reports `hx_disable=True` and `hx_disabled_elt` in a page, which have other names in htmx 4. The rest is different without a word:

- **Attributes are not inherited.** `hx_confirm` on a `tbody` does not protect the delete buttons in its rows, which then delete **without asking**. Set `hx_target`, `hx_swap`, `hx_headers` and the others on each element too, which works in both versions, or add `:inherited` to the name on the parent.
- **`hx_disable=True` does not protect from untrusted HTML.** Add `hx_ignore=True`. Alone, `hx_disable="this"` turns a button off during a request, like `hx_disabled_elt` in htmx 2.
- **`hx_confirm` runs a text that begins with `js:`.** Write `hx_confirm=t"{question}"` for a text from users.
- **Responses with 4xx and 5xx are swapped** into the page.
- **`hx_vals` sends a list as one text**, `"1,2"`. In `hx_headers`, a letter such as `ž` stops the request.
- **`hx_prompt` and `sse_connect` do nothing** without the extensions `hx-prompt` and `hx-sse` of htmx 4.
- **Events have other names and details**: `hx-on::after:swap` instead of `hx_on__after_swap`, and `event.detail.ctx`, for example in `attrs={"hx-on::after:request": "..."}`. Handlers read `div#results` from the header `HX-Target`, not only the id.

Names with a colon go to `attrs`. This works in htmx 2 and 4:

```python
from ludic.html import button, tbody, td, tr

delete = button("Delete", hx_delete="/people/1")
tbody(
    tr(td(delete)),
    hx_confirm="Are you sure?",
    attrs={"hx-confirm:inherited": "Are you sure?"},
)
```

To keep the inheritance and the errors of htmx 2, configure `Head`. It replaces the default of Ludic, so repeat the default swap:

```python
from ludic.catalog.pages import Head

Head(
    title="People",
    htmx_config={
        "defaultSwap": "outerHTML",
        "implicitInheritance": True,
        "noSwap": [204, 304, "4xx", "5xx"],
    },
)
```

The [guide of htmx](https://four.htmx.org/docs#migrating-from-htmx-2x-to-4x) lists all changes.
