# Type checkers

Ludic works best with mypy 2.0 or newer and its plugin:

```toml
[tool.mypy]
plugins = ["ludic.mypy_plugin"]
```

The plugin reports unknown, missing and wrong attributes of elements and of your own components, wrong children, children of elements such as `br`, and a page without `head` and `body`. An older mypy reports `PEP 750 template strings are not yet supported`. Update it, and do not change the t-strings to f-strings.

## Correct code that is reported

**Attributes from a function or a variable.** Give them a type from `ludic.attrs`. The values of a `dict[str, str]` do not fit all attributes, and a `dict[str, Any]` is not checked. `GlobalAttrs` has what every element allows. `InputAttrs`, `FormAttrs` and others have everything that this element allows.

```python
from typing import Unpack

from ludic.attrs import GlobalAttrs, InputAttrs
from ludic.catalog.forms import InputField
from ludic.html import input, td
from ludic.styles.types import CSSProperties


def error_attrs(name: str, error: str | None) -> GlobalAttrs:
    if not error:
        return {}
    return {"aria_invalid": "true", "aria_describedby": f"{name}-error"}


input(name="email", **error_attrs("email", "Required"))
# → <input name="email" aria-invalid="true" aria-describedby="email-error">


def TextField(label: str, **attrs: Unpack[InputAttrs]) -> InputField:
    return InputField(label=label, **attrs)


TextField("Phone", name="phone", type="tel")

WRAP: CSSProperties = {"white-space": "pre-wrap"}
td("text", style=WRAP)
```

**An attribute that can be passed twice**, such as `div(id="x", **self.attrs)`. It would really fail if `self.attrs` had an `id`. Merge them first:

```python
from typing import override

from ludic import Component, GlobalAttrs
from ludic.html import div
from ludic.types import AnyChildren


class Panel(Component[AnyChildren, GlobalAttrs]):
    @override
    def render(self) -> div:
        attrs: GlobalAttrs = {**self.attrs, "id": "panel"}
        return div(*self.children, **attrs)
```

**`None` as a child.** It renders nothing, but it is reported, because it is often a mistake. Write `name or ""`, or `p(error) if error else ""`. `Form` and others that take only elements do not accept the text `""`, so write `[p(error)] if error else []` there.

**A t-string for an attribute of your own component.** `str` in your `Attrs` means that `render()` can use it as a text. If the component only passes it on, declare it as `AttrText`, and use `GlobalAttrsOf[AttrText]` instead of `GlobalAttrs`:

```python
from typing import override

from ludic import Component
from ludic.attrs import AttrText, GlobalAttrsOf
from ludic.html import a


class ProfileAttrs(GlobalAttrsOf[AttrText]):
    to: AttrText


class Profile(Component[str, ProfileAttrs]):
    @override
    def render(self) -> a:
        return a(*self.children, href=self.attrs["to"], **self.attrs_for(a))


Profile("Ann", to=t"/people/{7}", id=t"person-{7}")
# → <a href="/people/7" id="person-7">Ann</a>
```

Values in `style`, in the list `classes`, and attributes with a fixed list of values, such as `type`, need `str`.

**`map`, `reversed` and lists inside of lists** render their items, but only a list, a tuple and a generator of children are in the types. Write `[li(name) for name in names]`.

**`Table` with rows made of `tr`.** As the type that a function returns, `Table` alone means `Table[TableHead, TableRow]`. Write `Table[TableHead, tr]`.

## ty, pyright and Pyrefly

They have no plugins, so they do not know the attributes of your own components. Tell them with `__init__`, as the components of the catalog do:

```python
from typing import Unpack, override

from ludic import Attrs, Component
from ludic.html import span


class BadgeAttrs(Attrs):
    count: int


class Badge(Component[str, BadgeAttrs]):
    def __init__(self, *children: str, **attrs: Unpack[BadgeAttrs]) -> None:
        super().__init__(*children, **attrs)

    @override
    def render(self) -> span:
        return span(*self.children, t" ({self.attrs['count']})")


Badge("Mail", count=3)
# → <span>Mail (3)</span>
```

- **ty** reports wrong children, wrong values, and missing attributes of components with `__init__`. It allows unknown attributes everywhere, so `clas="x"` passes.
- **pyright** and Pylance, in VS Code and Cursor, also report unknown attributes.
- **Pyrefly** reports only unknown attributes of elements.

So run mypy with the plugin too, at least in CI.
