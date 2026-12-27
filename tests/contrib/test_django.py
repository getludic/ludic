import os
from typing import Any

import pytest
from django.http import HttpRequest
from django.template import Context, Engine
from django.utils.html import conditional_escape, format_html
from django.utils.safestring import mark_safe

from ludic.attrs import GlobalAttrs
from ludic.base import BaseElement
from ludic.components import Component
from ludic.contrib.django import LudicMiddleware, LudicResponse
from ludic.html import b, div, p

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.contrib")


PAYLOAD = "<script>"


class Greeting(Component[str, GlobalAttrs]):
    def render(self) -> div:
        return div(b("Hi "), *self.children)


def render(template: str, **context: Any) -> str:
    """Render a Django template, which has autoescaping on by default."""
    return str(Engine().from_string(template).render(Context(context)))


@pytest.mark.parametrize(
    "template",
    [
        "{{ element }}",
        "{% autoescape off %}{{ element }}{% endautoescape %}",
        "{{ element|safe }}",
        "{% for item in items %}{{ item }}{% endfor %}",
        "{{ items|join:', ' }}",
        "{% firstof element %}",
        "{% with other=element %}{{ other }}{% endwith %}",
    ],
)
def test_django_template_renders_elements(template: str) -> None:
    for element, expected in (
        (p(PAYLOAD, title='"'), '<p title="&quot;">&lt;script&gt;</p>'),
        (Greeting(PAYLOAD), "<div><b>Hi </b>&lt;script&gt;</div>"),
    ):
        assert render(template, element=element, items=[element]) == expected


def test_django_template_escapes_everything_else() -> None:
    element = p("a")
    escaped = "&lt;p&gt;a&lt;/p&gt;"

    assert render("{{ evil }}{{ element }}", evil=PAYLOAD, element=element) == (
        "&lt;script&gt;<p>a</p>"
    )
    assert render("{{ text }}", text=element.to_html()) == escaped
    assert render("{{ text }}", text=str(element) + PAYLOAD) == (
        f"{escaped}&lt;script&gt;"
    )
    assert render("{{ text }}", text=f"{element!s}{PAYLOAD}") == (
        f"{escaped}&lt;script&gt;"
    )
    assert render("{{ evil|add:text }}", evil=PAYLOAD, text=str(element)) == (
        f"&lt;script&gt;{escaped}"
    )
    # The way to write the source of an element, e.g. in an attribute
    assert render("{{ element|force_escape }}", element=element) == escaped


def test_django_response() -> None:
    assert LudicResponse(p("test")).content == b"<p>test</p>"


def test_django_does_not_escape_elements() -> None:
    element: Any = p("a & b")
    assert conditional_escape(element) == "<p>a &amp; b</p>"
    assert format_html("<main>{}</main>", p("test")) == "<main><p>test</p></main>"


def test_django_safe_strings_are_not_escaped() -> None:
    assert p(mark_safe("<b>test</b>")).to_html() == "<p><b>test</b></p>"  # noqa: S308
    assert p("<b>test</b>").to_html() == "<p>&lt;b&gt;test&lt;/b&gt;</p>"


def test_django_middleware() -> None:
    get_response_called = False

    def get_response(_: HttpRequest) -> LudicResponse:
        nonlocal get_response_called
        get_response_called = True

        assert len(BaseElement.formatter.get()) == 0
        response = LudicResponse(f"{p("does not clean up cache")}")
        assert len(BaseElement.formatter.get()) == 1
        return response

    middleware = LudicMiddleware(get_response)
    middleware(HttpRequest())

    assert get_response_called
    assert len(BaseElement.formatter.get()) == 0


def test_context_set_in_render_does_not_stay_on_a_shared_component() -> None:
    class ShowsUser(Component[str, GlobalAttrs]):
        def render(self) -> p:
            return p(str(self.context.get("user")))

    class SetsUser(Component[str, GlobalAttrs]):
        def render(self) -> div:
            if user := next(users):
                self.context["user"] = user
            return div(ShowsUser())

    users = iter(["first", None] * 2)
    shared = SetsUser()

    for element in (shared, div(shared)):
        assert b"<p>first</p>" in LudicResponse(element).content
        assert b"<p>None</p>" in LudicResponse(element).content
