# HTML, addresses and values from users

Texts are always escaped, as children and in attributes, so names, comments and the like need nothing from this file.

- **HTML that users wrote:** clean it first with a library made for that, and only then wrap it in `Safe`. With htmx 2, put it into an element with `hx_disable=True`, with htmx 4 `hx_ignore=True`, so that attributes such as `hx-get` in it do nothing.
- `Safe(...)` and `JavaScript(...)` from `ludic.types` are not escaped, so nothing from users may be in them, not even a part. The results of `markupsafe.Markup` and of `mark_safe` of Django are trusted as children in the same way.
- **An address of a link** can begin with `javascript:`. Escaping does not help, so allow only `http` and `https` before you write it to `href`.
- **Values for JavaScript:** never put them into the code of a `script` or of attributes such as `on_click`. Write them into an attribute, and read them there:

```python
from ludic.html import button, script
from ludic.types import JavaScript

name = "Ann's dog"
button("Greet", dataset={"name": name}, on_click="greet(this.dataset.name)")
script(JavaScript("function greet(name) { alert(name) }"))
```
