# Values in JavaScript, CSS and addresses

A value is only data. Only what you wrote in the source is code. So write code with values as a **t-string**, and Ludic writes each value as a literal of JavaScript or CSS:

```python
from ludic.html import a, button, div, script, style

name, settings, url = "Ann's dog", {"dark": True}, "https://example.com/a.png"

button("Hi", on_click=t"greet({name})")
# → <button onclick="greet(&quot;Ann\u0027s dog&quot;)">Hi</button>

script(t"start({settings})")
# → <script>start({"dark": true})</script>

button("Hi", on_click=t"greet('Dear {name}')")
div(hx_vals={"id": 7, "name": name})
div("Hi", style={"color": "red"})
style(t".avatar {{ background: url('{url}') }}")

# Alpine.js:
div(attrs={"x-data": t"{{ open: false, name: {name} }}"})
# → <div x-data="{ open: false, name: &quot;Ann\u0027s dog&quot; }"></div>

# An address from users. One with "javascript:" does nothing:
a("Profile", href=url)
```

- **No quotes around a value**, except in a longer text, and no `json.dumps`. Pass the dictionary, the list or the value itself. A set or a generator needs `sorted(...)` or `list(...)`, an object a dictionary with its data.
- **Never put values into code with an f-string**, also not in `JavaScript(f"...")` or `Safe(f"...")`. Ludic gets a finished text there and cannot find the value, so a user can write code.
- `JavaScript("...")` marks code that you wrote, `Safe("...")` CSS that you wrote. Both are in `ludic.types`. A script without values and special characters needs no mark.
- A `CodeWarning` says that a value looks like code but is used as data. Pass the right type, or mark code that you wrote. Never mark a value from users to silence it.
- Never take names of attributes or keys of `x-data` from users.
- Ludic does not read hyperscript, filters in `hx_trigger`, Datastar, Vue.js, AngularJS and Knockout. For the first two, put the value into `dataset={"name": name}` and read it there. The others run code from more places, also from texts with `{{ }}`, so keep values from users out of the part of the page that they read, or pass them as `script(t"{data}", type="application/json")`.
