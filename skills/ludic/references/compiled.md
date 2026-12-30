# Faster rendering of long tables

`compiled` writes the constant HTML of a function only once. A table with 1,000 rows then renders about five times faster. The HTML is the same.

```python
from ludic import compiled
from ludic.html import b, button, table, td, tr


@compiled
def PersonRow(id: int, name: str) -> tr:
    return tr(
        td(b("Name: "), name),
        td(button("Delete", hx_delete=f"/people/{id}")),
        id=f"person-{id}",
    )


table(PersonRow(id, name) for id, name in [(1, "Ann")])
# → <table><tr id="person-1"><td><b>Name: </b>Ann</td><td><button hx-delete="/people/1">Delete</button></td></tr></table>
```

- Use it for functions in a module that render many times. For one page with a few rows it does not matter.
- Only elements of `ludic.html` get faster. Components do not, including the catalog, and `render()` of a component with `classes` gets slower. So write the rows of a `Table` as `tr` with `td`.
- Use f-strings in attributes there. A t-string gives the same HTML, but its element renders at the normal speed.
- A warning says when nothing was compiled, and why. `PersonRow.__skipped__` lists the elements that were left out, for example because of `**attrs`.

If a page is still slow, look for its queries first. Rendering takes milliseconds.
