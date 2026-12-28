"""The pages as templates for Jinja2, MiniJinja and Django."""

from collections.abc import Callable
from importlib import import_module
from typing import Any

from ..data import CARDS, COUNTRIES, FIELDS, LOREM, NOTE, PARAGRAPHS, PEOPLE
from .common import HTMX_CONFIG, Case, get_css

TEMPLATES = {
    "fragment.html": """
<div id="person"><p><b>Name: </b>{{ person.name }}</p>
<p><b>Email: </b>{{ person.email }}</p>
<button hx-get="/people/{{ person.id }}/edit" hx-target="#person" hx-swap="outerHTML"
 class="btn btn-primary">Edit</button></div>
""",
    "form.html": """<!doctype html>
<html lang="en"><head><title>Edit Contact</title></head><body><h1>Edit Contact</h1>
<form id="contact" hx-post="/contacts/1" hx-target="this">
{% for field in fields %}
<div class="field"><label for="{{ field.name }}">{{ field.label }}</label>
<input type="{{ field.type }}" id="{{ field.name }}" name="{{ field.name }}"
 value="{{ field.value }}" required></div>
{% endfor %}
<div class="field"><label for="country">Country</label>
<select id="country" name="country">
{% for value, text in countries %}
<option value="{{ value }}"{% if value == "c7" %} selected{% endif %}>{{ text }}\
</option>
{% endfor %}
</select></div>
<div class="field"><label for="note">Note</label>
<textarea id="note" name="note" rows="5">{{ note }}</textarea></div>
<button type="submit" class="btn">Save</button></form></body></html>
""",
    "table.html": """
<table class="table"><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Role</th>
<th>Active</th><th></th></tr></thead><tbody>
{% for person in people %}
<tr id="person-{{ person.id }}"><td>{{ person.id }}</td><td>{{ person.name }}</td>
<td><a href="mailto:{{ person.email }}">{{ person.email }}</a></td>
<td>{{ person.role }}</td><td>{% if person.active %}Yes{% else %}No{% endif %}</td>
<td><button hx-delete="/people/{{ person.id }}" hx-target="closest tr" class="btn">\
Delete</button></td></tr>
{% endfor %}
</tbody></table>
""",
    "catalog.html": """
<div class="stack"><h1>Projects</h1><div class="grid">
{% for card in cards %}
<div class="card"><h3>{{ card.title }}</h3>
<p>{{ card.text }}<a href="{{ card.url }}">Read more</a></p>
<div class="box"><div class="box"><div class="stack"><dl>
<dt>Owner</dt><dd>{{ card.owner }}</dd>
<dt>Open Tasks</dt><dd>{{ card.tasks }}</dd>
</dl><span class="cluster">
<button hx-post="{{ card.url }}" class="btn primary">Join</button>
<a href="{{ card.url }}" class="btn">Detail</a></span></div></div></div></div>
{% endfor %}
</div></div>
""",
    "text.html": """
<div>
{% for item in paragraphs %}
<p>Dear <b>{{ item.user }}</b>, you have {{ item.count }} new <em>messages</em> for \
{{ "%.2f"|format(item.price) }} EUR. {{ lorem }}See <a href="{{ item.url }}">\
the article</a> for more.</p>
{% endfor %}
</div>
""",
    "page.html": """<!doctype html>
<html lang="en"><head><title>{{ title }}</title><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="htmx-config" content="{{ config }}"><style type="text/css">{{ css|safe }}\
</style></head><body><div class="stack"><h1>{{ title }}</h1><p>{{ lorem }}</p>
<a href="/login">Sign in</a></div></body></html>
""",
}
TEMPLATES["cards.html"] = TEMPLATES["catalog.html"]

# The rest of the templates is the same in Django, it only has other filters.
# The filter floatformat would round the prices differently from the other libraries.
DJANGO_TEMPLATES = {
    **TEMPLATES,
    "text.html": """
<div>
{% for item in paragraphs %}
<p>Dear <b>{{ item.user }}</b>, you have {{ item.count }} new <em>messages</em> for \
{{ item.price|stringformat:".2f" }} EUR. {{ lorem }}See <a href="{{ item.url }}">\
the article</a> for more.</p>
{% endfor %}
</div>
""",
}


def _get_cases(get_render: Callable[[str], Callable[[Any], str]]) -> dict[str, Case]:
    page = {
        "title": "Welcome",
        "config": HTMX_CONFIG,
        "css": get_css(),
        "lorem": LOREM,
    }
    contexts: dict[str, Callable[[], dict[str, Any]]] = {
        "fragment": lambda: {"person": PEOPLE[9]},
        "form": lambda: {"fields": FIELDS, "countries": COUNTRIES, "note": NOTE},
        "table": lambda: {"people": PEOPLE},
        "cards": lambda: {"cards": CARDS},
        "catalog": lambda: {"cards": CARDS},
        "text": lambda: {"paragraphs": PARAGRAPHS, "lorem": LOREM},
        "page": lambda: page,
    }
    return {
        name: (context, get_render(f"{name}.html"))
        for name, context in contexts.items()
    }


def jinja2_cases() -> dict[str, Case]:
    jinja2: Any = import_module("jinja2")
    env = jinja2.Environment(
        loader=jinja2.DictLoader(TEMPLATES), autoescape=True, trim_blocks=True
    )
    return _get_cases(lambda name: env.get_template(name).render)


def minijinja_cases() -> dict[str, Case]:
    minijinja: Any = import_module("minijinja")
    env = minijinja.Environment(templates=TEMPLATES, trim_blocks=True)

    def get_render(name: str) -> Callable[[Any], str]:
        return lambda context: str(env.render_template(name, **context))

    return _get_cases(get_render)


def django_cases() -> dict[str, Case]:
    """Set Django up like a project does, which is possible only once in a process."""
    django: Any = import_module("django")
    conf: Any = import_module("django.conf")
    conf.settings.configure(
        DEBUG=False,
        # The other libraries do not localize the numbers, and Django is faster without.
        USE_I18N=False,
        TEMPLATES=[
            {
                "BACKEND": "django.template.backends.django.DjangoTemplates",
                "OPTIONS": {
                    "autoescape": True,
                    "loaders": [
                        ("django.template.loaders.locmem.Loader", DJANGO_TEMPLATES)
                    ],
                },
            }
        ],
    )
    django.setup()
    loader: Any = import_module("django.template.loader")
    return _get_cases(lambda name: loader.get_template(name).render)
