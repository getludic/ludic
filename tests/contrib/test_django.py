import os
from typing import Any, cast, override

import django
import pytest
from django.http import HttpRequest
from django.template import Context, Engine
from django.test import RequestFactory
from django.utils.functional import lazystr
from django.utils.html import conditional_escape, format_html
from django.utils.safestring import mark_safe

from ludic.attrs import GlobalAttrs
from ludic.base import BaseElement
from ludic.checks import PathValueWarning, check_attributes
from ludic.components import Component
from ludic.contrib.django import LudicMiddleware, LudicResponse
from ludic.elements import Blank
from ludic.html import b, div, p
from ludic.types import Safe
from ludic.web import LudicApp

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
    evil = b('" onfocus="alert(1)').to_html()
    assert render('<i title="{{ text }}">', text=evil).count('"') == 2
    assert render("{{ text }}", text=f"{element}{PAYLOAD}") == (
        f"{escaped}&lt;script&gt;"
    )
    assert render("{{ evil|add:text }}", evil=PAYLOAD, text=str(element)) == (
        f"&lt;script&gt;{escaped}"
    )
    # The way to write the source of an element, e.g. in an attribute
    assert render("{{ element|force_escape }}", element=element) == escaped


def test_django_response() -> None:
    assert LudicResponse(p("test")).content == b"<p>test</p>"


def test_django_response_with_tstring() -> None:
    response = LudicResponse(t"{1.5:.2f} {t'{b("x")}'} {'<i>'} {Safe('<i>')!s}")
    assert response.content == b"1.50 <b>x</b> &lt;i&gt; &lt;i&gt;"


def test_django_response_escapes_texts() -> None:
    text = b"&lt;script&gt;"
    assert LudicResponse(PAYLOAD).content == text
    assert LudicResponse(f"Hi {PAYLOAD}").content == b"Hi " + text
    assert LudicResponse(cast(Any, lazystr(PAYLOAD))).content == text
    assert LudicResponse(cast(Any, ["<", p("<")])).content == b"&lt;<p>&lt;</p>"
    # Only the exact HTML of an element is trusted
    assert LudicResponse(p("a").to_html() + PAYLOAD).content == (
        b"&lt;p&gt;a&lt;/p&gt;" + text
    )
    assert LudicResponse().content == b""


@pytest.mark.parametrize("element", [p("<"), Greeting("<"), Blank("<", b("x"))])
def test_django_response_with_html(element: Any) -> None:
    expected = element.to_html().encode()
    for content in (element, str(element), element.to_html()):
        assert LudicResponse(content).content == expected
    assert LudicResponse(Safe("<b>")).content == b"<b>"
    assert LudicResponse(mark_safe("<b>")).content == b"<b>"  # noqa: S308


def test_django_response_with_own_to_html() -> None:
    class Own(p):
        @override
        def to_html(self) -> str:
            return "<b>own</b>"

    class OwnComponent(Greeting):
        @override
        def to_html(self) -> str:
            return f"<main>{super().to_html()}</main>"

    assert LudicResponse(Own()).content == b"<b>own</b>"
    assert LudicResponse(OwnComponent("<")).content == (
        b"<main><div><b>Hi </b>&lt;</div></main>"
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"content_type": "text/plain"},
        {"content_type": "application/json; charset=utf-8"},
        {"headers": {"content-type": "text/csv"}},
    ],
)
def test_django_response_with_another_type(kwargs: Any) -> None:
    text = '{"a": "<&>"}'
    assert LudicResponse(text, **kwargs).content == text.encode()
    assert LudicResponse(p("<"), **kwargs).content == b"<p>&lt;</p>"
    assert LudicResponse(cast(Any, lazystr(text)), **kwargs).content == text.encode()


@pytest.mark.parametrize(
    "content_type",
    [
        *("text/html", "TEXT/HTML; charset=utf-8", "application/xhtml+xml"),
        *("", "*/*", "unknown/unknown", "x"),  # Browsers can read these as HTML
    ],
)
def test_django_response_with_type_of_html(content_type: str) -> None:
    text = b"&lt;script&gt;"
    assert LudicResponse(PAYLOAD, content_type).content == text
    assert LudicResponse(PAYLOAD, content_type=content_type).content == text
    headers = {"Content-Type": content_type}
    assert LudicResponse(PAYLOAD, headers=headers).content == text


@pytest.mark.parametrize(
    ("content_type", "expected"),
    [
        *[
            (name, "a '<\\'\"' 1 [<]")
            for name in ("text/plain", "text/csv; a=b", "text/markdown", "text/yaml")
        ],
        *[
            (name, "a '<\\'\"' 1 [<]")
            for name in ("text/calendar", "text/tab-separated-values")
        ],
        *[
            (name, "a '\\u003c\\u005c\\u0027\\u0022' 1 [\"\\u003c\"]")
            for name in (
                *("text/javascript", "application/x-javascript; a=b"),
                # The name of a template for HTML in a script
                *("text/html,text/javascript", "text/x-template+json"),
            )
        ],
        *[
            (name, "a '\\u003c\\u005c\\u0027\\u0022' 1 [\"\\u003c\"]")
            for name in ("Application/JSON", "application/problem+json")
        ],
        ("text/css", "a '\\3c \\5c \\27 \\22 ' 1 [\\3c ]"),
        *[
            (name, "a '&lt;\\'\"' 1 [&lt;]")
            for name in ("text/html", "image/svg+xml", "application/rss+xml", "")
        ],
        *[
            (name, "a '&lt;\\'\"' 1 [&lt;]")
            for name in ("text/event-stream", "*/*", "unknown/unknown", "a/b")
        ],
    ],
)
def test_django_response_with_tstring_of_a_type(
    content_type: str, expected: str
) -> None:
    content = t"a '{'<\\\'"'}' {1} [{'<'}]"
    response = LudicResponse(content, content_type=content_type)
    assert response.content.decode() == expected


def test_django_response_with_a_list_for_a_type() -> None:
    def create(content: Any, content_type: str) -> Any:
        return LudicResponse(content, content_type=content_type).content

    items = [t"f({'a'}); ", "g()"]
    assert create(items, "text/javascript") == b'f("a"); g()'
    assert create([items, None, p("a")], "text/ecmascript") == (
        b'f("a"); g()"\\u003cp\\u003ea\\u003c\\u002fp\\u003e"'
    )
    css = [t"a {{ color: {'red} b {top: 0'} }}", None, [" p {}"]]
    assert create(css, "text/css") == (
        b"a { color: red\\7d \\20 b\\20 \\7b top\\3a \\20 0 } p {}"
    )
    assert create([t"{'<'}{1}{None}{['>']}"], "text/plain") == b"<1>"
    assert create(["<", p("<")], "image/svg+xml") == b"&lt;<p>&lt;</p>"
    assert create(t"{ {'a': [1]} }", "application/json") == b'{"a": [1]}'
    assert create(None, "text/plain") == b""


def test_django_response_with_bytes() -> None:
    for content in (b"<b>", memoryview(b"<b>")):
        assert LudicResponse(cast(Any, content)).content == b"<b>"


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

        response = LudicResponse(f"{p('does not clean up cache')}")
        return response

    middleware = LudicMiddleware(get_response)
    middleware(HttpRequest())

    assert get_response_called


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


def test_views_do_not_get_values_from_the_query() -> None:
    def show(request: HttpRequest, page: int = 1) -> LudicResponse:
        return LudicResponse(p(request.GET["page"], " ", page))

    get_response: Any = show
    response = LudicMiddleware(get_response)(RequestFactory().get("/?page=2"))
    assert response.content == b"<p>2 1</p>"


def test_record_in_a_path(request: pytest.FixtureRequest) -> None:
    """The text of a record is for people, also in an application with Starlette."""
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    request.addfinalizer(lambda: check_attributes(was_enabled))
    check_attributes()
    django.setup()
    from django.contrib.auth.models import Group

    app = LudicApp()

    @app.get("/{group}")
    def show(group: str) -> p:
        return p(group)

    with pytest.warns(PathValueWarning, match="the whole Group as 'group'"):
        assert app.url_path_for(show, group=Group(name="staff")) == "/staff"
