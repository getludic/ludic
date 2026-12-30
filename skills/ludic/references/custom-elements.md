# Web components

To use an element such as `<md-outlined-button>`, inherit from `Element` (not `Component`), set `html_name`, and write its attributes as a `TypedDict`:

```python
from typing import Literal

from ludic.attrs import GlobalAttrs
from ludic.elements import Element
from ludic.html import p, span
from ludic.types import AnyChildren


class MdButtonAttrs(GlobalAttrs, total=False):
    href: str
    trailing_icon: bool
    touch_target: Literal["none", "wrapper"]


class MdOutlinedButton(Element[AnyChildren, MdButtonAttrs]):
    html_name = "md-outlined-button"


button = MdOutlinedButton("Next", span("→", slot="icon"), touch_target="none")

p(t"Continue: {button}")
# → <p>Continue: <md-outlined-button touch-target="none">Next<span slot="icon">→</span></md-outlined-button></p>
```

- **Names:** `trailing_icon` renders as `trailing-icon`. A name that is not valid in Python goes to `attrs={"@click": "next"}`, which type checkers do not check.
- **Attributes of every element:** `GlobalAttrs` allows `id`, `class_`, `slot`, `hx_get`, `on_click` and others. With `Attrs`, only your own are allowed.
- **Values:** `True` renders the attribute, `None`, `False` and `""` leave it out. If the element reads the text `true` or `false`, declare `Literal["true", "false"]`. For JSON, declare `str` and pass `json.dumps(...)`, because a dictionary renders as CSS.
- **Children:** use `NoChildren` from `ludic.types` for an element without them. Do not set `void_element`, because custom elements always need the closing tag.
- **JavaScript:** Ludic writes only the tag. Load the script that defines the element, for example with `script(type="module", src="/static/button.js")` in `Head(...)`.

## A whole library

Web Awesome, Shoelace, Material Web and others publish a Custom Elements Manifest, `custom-elements.json`. Download the one for the version in your project and generate the classes from it:

```bash
python -m ludic.contrib.cem custom-elements.json webawesome.py
```

`<wa-button with-caret>` becomes the class `WaButton` with the argument `with_caret`, with the documentation from the manifest.

- The command is experimental, so the generated code can change in a minor version.
- Do not edit the generated module. Run the command again after an update of the library or of Ludic.
- The type `Unmapped` means that the manifest does not say clearly which values are allowed. The docstring has the original type.
- Attributes that cannot be arguments are named in the docstring of the class. Pass them in `attrs`.
