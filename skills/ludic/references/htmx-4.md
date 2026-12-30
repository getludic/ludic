# htmx 4

`Body(..., htmx_version="4.0.2")` loads htmx 4. Without a version, `Body(htmx_enabled=True)` loads htmx 2. The HTML of a page stays the same, but some attributes behave differently, so check these before you move a page:

- **Attributes are not inherited.** `hx_confirm` on a `tbody` no longer protects the delete buttons in its rows, which then delete **without asking**. The same goes for `hx_target`, `hx_swap`, `hx_headers`, `hx_boost` and the others. Set them on each element, or add `:inherited` to the name on the parent.
- **`hx_disable` does not protect from untrusted HTML any more.** It now says which elements are disabled during a request. The old meaning has `hx_ignore=True`.
- **`hx_disabled_elt` does nothing.** Its new name is `hx_disable`, for example `hx_disable="this"`.
- **`hx_confirm` runs a text that begins with `js:`.** Write `hx_confirm=t"{question}"` for a text from users.
- **Responses with 4xx and 5xx are swapped** into the page.
- **`hx_boost` follows the default swap**, which `Head` sets to `outerHTML`. htmx 2 always used `innerHTML` for boosted links. Add `hx_swap="innerHTML"` to them.
- **Events have new names**, such as `htmx:before:request` for `htmx:beforeRequest`. The headers `HX-Trigger-After-Swap` and `HX-Trigger-After-Settle` do nothing, use `HX-Trigger`.

Names with a colon go to `attrs`. This works in htmx 2 and 4:

```python
from ludic.html import button, div, tbody, td, tr
from ludic.types import Safe

tbody(
    tr(td(button("Delete", hx_delete="/people/1"))),
    hx_confirm="Are you sure?",
    attrs={"hx-confirm:inherited": "Are you sure?"},
)

sanitized_html = "<p>Already sanitized</p>"
div(Safe(sanitized_html), hx_disable=True, hx_ignore=True)
```

To keep the inheritance and the errors of htmx 2 in a whole page, configure `Head`. It replaces the default of Ludic, so repeat the default swap:

```python
from ludic.catalog.pages import Head

Head(
    title="People",
    htmx_config={
        "defaultSwapStyle": "outerHTML",  # htmx 2
        "defaultSwap": "outerHTML",  # htmx 4
        "implicitInheritance": True,
        "noSwap": [204, 304, "4xx", "5xx"],
    },
)
```

This does not bring back the old `hx_disable`. The [guide of htmx](https://four.htmx.org/docs#migrating-from-htmx-2x-to-4x) lists all changes.
