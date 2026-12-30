"""Elements in templates of the real Jinja2, which looks for ``__html__``."""

from typing import Any

import pytest
from jinja2 import Environment

from ludic.attrs import GlobalAttrs
from ludic.components import Component
from ludic.html import b, div, p

PAYLOAD = "<script>"


class Greeting(Component[str, GlobalAttrs]):
    def render(self) -> div:
        return div(b("Hi "), *self.children)


ELEMENTS = [
    (p(PAYLOAD, title='"'), '<p title="&quot;">&lt;script&gt;</p>'),
    (Greeting(PAYLOAD), "<div><b>Hi </b>&lt;script&gt;</div>"),
]


def render(template: str, autoescape: bool = True, **context: Any) -> str:
    environment = Environment(autoescape=autoescape)  # noqa: S701
    return str(environment.from_string(template).render(context))


@pytest.mark.parametrize("autoescape", [True, False])
@pytest.mark.parametrize(
    "template",
    [
        "{{ element }}",
        "{{ element|safe }}",
        "{% for item in items %}{{ item }}{% endfor %}",
        "{{ items|join(', ') }}",
        "{% set other = element %}{{ other }}",
        "{% macro show(item) %}{{ item }}{% endmacro %}{{ show(element) }}",
    ],
)
def test_template_renders_elements(template: str, autoescape: bool) -> None:
    for element, expected in ELEMENTS:
        context = {"element": element, "items": [element]}
        assert render(template, autoescape, **context) == expected


@pytest.mark.parametrize("autoescape", [True, False])
def test_template_renders_string_of_element(autoescape: bool) -> None:
    for element, expected in ELEMENTS:
        for text in (str(element), f"{element}"):
            assert render("{{ text }}", autoescape, text=text) == expected


def test_template_escapes_text_with_element() -> None:
    element = p("a")
    escaped = "&lt;p&gt;a&lt;/p&gt;"

    assert render("{{ text }}", text=f"{element} text") == f"{escaped} text"
    assert render("{{ text }}", text=element.to_html()) == escaped
    evil = b('" onfocus="alert(1)').to_html()
    assert render('<i title="{{ text }}">', text=evil).count('"') == 2
    assert render("{{ text }}", text=f"{element}{PAYLOAD}") == (
        f"{escaped}&lt;script&gt;"
    )
    # The way to write the source of an element, e.g. in an attribute
    for value in (element, str(element), element.to_html()):
        assert render("{{ value|forceescape }}", value=value) == escaped


@pytest.mark.parametrize("template", ["{{ evil }}{{ value }}", "{{ evil ~ value }}"])
def test_template_escapes_other_values_next_to_element(template: str) -> None:
    for value in (p("a"), str(p("a"))):
        assert render(template, evil=PAYLOAD, value=value) == "&lt;script&gt;<p>a</p>"


def test_template_without_autoescaping_escapes_nothing_itself() -> None:
    element = p(PAYLOAD)
    assert render("{{ evil }}{{ element }}", False, evil=PAYLOAD, element=element) == (
        "<script><p>&lt;script&gt;</p>"
    )
    assert render("{{ text }}", False, text=f"{element} text") == (
        "<p>&lt;script&gt;</p> text"
    )
