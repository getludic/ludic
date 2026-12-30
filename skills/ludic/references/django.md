# Ludic in Django, and in templates of Jinja2

`pip install "ludic[django]"`

```python
from django.http import HttpRequest
from django.middleware.csrf import get_token

from ludic.catalog.forms import InputField
from ludic.contrib.django import LudicResponse
from ludic.html import button, form, input


def index(request: HttpRequest) -> LudicResponse:
    content = form(
        input(type="hidden", name="csrfmiddlewaretoken", value=get_token(request)),
        InputField(label="Name", name="name"),
        button("Save"),
        method="post",
    )
    return LudicResponse(content, status=200)
```

- `LudicResponse` takes the same arguments as `HttpResponse`. Always use it for elements. It escapes a plain text, so pass an element, or `Safe` for finished HTML.
- A form with the method `post` needs the token, as above. For htmx, set `hx_headers={"X-CSRFToken": get_token(request)}` on a parent of the elements.
- `Parser[Book](request.POST)` checks and converts a form as in [forms.md](forms.md), and `create_fields` shows its errors. Files are only in `request.FILES`.
- URLs come from `django.urls.reverse`, which returns only the path.
- Add `"ludic.contrib.django.LinkedStyles"` to `MIDDLEWARE`. Without it, the styles are in every page, see [linked-styles.md](linked-styles.md).

## An element in a template

`{{ element }}` in a template of Django or Jinja2 renders the element. Do that only between tags. Inside of an attribute, write `{{ element|force_escape }}`, in Jinja2 `{{ element|forceescape }}`.

The template also needs the styles of all catalog components in it: `{{ styles }}` in the `head`, with `styles = style.from_components(ButtonLink, Table)` and `style` from `ludic.html`.
