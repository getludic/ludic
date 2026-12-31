"""Pages that create their head and body by themselves."""

import re
from typing import Any

import pytest

from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.html import body, h1, head, header, main, meta, script
from ludic.styles.themes import DarkTheme, LightTheme


def test_attributes_go_to_their_places() -> None:
    page = HtmlPage(
        header("Menu"),
        None,
        main(h1("Orders")),
        "end",
        title="Orders",
        favicon="/i.ico",
        load_styles=False,
        htmx_path="/htmx.js",
        lang="en",
        id="page",
        on_pageshow="show()",
    )
    expected = HtmlPage(
        Head(title="Orders", favicon="/i.ico", load_styles=False),
        Body(
            *(header("Menu"), None, main(h1("Orders")), "end"),
            htmx_path="/htmx.js",
            on_pageshow="show()",
        ),
        lang="en",
        id="page",
    )
    assert page.to_html() == expected.to_html()
    assert '<html lang="en" id="page"><head><title>Orders</title>' in page.to_html()


def test_description_for_search_engines() -> None:
    text = 'Bread & "rolls"'
    page = HtmlPage("x", title="A", description=text, lang="en").to_html()
    expected = '<meta name="description" content="Bread &amp; &quot;rolls&quot;">'
    assert f"<title>A</title>{expected}<meta charset" in page
    assert '<html lang="en">' in page
    assert expected in HtmlPage(Head(description=text), main("x")).to_html()
    for nothing in (None, ""):
        assert "description" not in Head(description=nothing).to_html()


def test_two_elements_are_the_content() -> None:
    page = HtmlPage(header("a"), main("b"), load_styles=False).to_html()
    assert "<body><header>a</header><main>b</main></body>" in page
    assert "<body></body>" in HtmlPage(load_styles=False).to_html()
    assert "<body>ab</body>" in HtmlPage(["a", "b"], load_styles=False).to_html()


def test_own_head_or_body_is_used() -> None:
    own_head = Head(meta(name="author", content="Ann"), title="A", load_styles=False)
    page = HtmlPage(own_head, main("x"), htmx_version="2.0.11", lang="en").to_html()
    assert "Ann" in page and "<title>A</title>" in page
    assert '<body><main>x</main><script src="' in page

    page = HtmlPage(Body("x", id="b"), title="A", load_styles=False).to_html()
    assert "<title>A</title>" in page and '<body id="b">x</body>' in page


def test_attributes_go_to_the_given_head_and_body() -> None:
    """Without an error, a page once had no htmx because of this."""
    own_head, own_body = Head(meta(name="a"), load_styles=False), Body("x", id="b")
    attrs: Any = {"title": "A", "htmx_version": "2.0.11", "compact": True}
    page = HtmlPage(own_head, own_body, **attrs, lang="en").to_html()
    assert '<html lang="en"><head><title>A</title>' in page
    assert '<body id="b" class="compact">' in page
    assert page.count("htmx.org@2.0.11") == 1
    # Each of them can be alone, and it can be in another page too
    assert "<title>A</title>" in HtmlPage(own_head, "x", title="A").to_html()
    assert "htmx.org@2" in HtmlPage(own_body, htmx_version="2").to_html()
    assert "<title>Ludic App</title>" in HtmlPage(own_head, own_body).to_html()


def test_own_attributes_of_the_head_and_the_body_win() -> None:
    parts = (
        Head(title="A", favicon=None, load_styles=False),
        Body("x", htmx_path="/x.js"),
    )
    page = HtmlPage(*parts, title="B", favicon="/i.ico", htmx_version="2").to_html()
    assert "<title>A</title>" in page and "i.ico" not in page
    assert '<script src="/x.js">' in page and "unpkg" not in page
    page = HtmlPage(Head(htmx_version="2.0.11"), "x", htmx_version="4").to_html()
    assert "htmx.org@2.0.11" in page and "htmx.org@4" not in page


def test_elements_cannot_have_the_attributes() -> None:
    page = HtmlPage(head(), body("x"), title="tooltip").to_html()
    assert '<html title="tooltip"><head></head><body>x</body>' in page


def test_htmx_in_the_head() -> None:
    """Its documentation loads it there, so it is the first place where people try."""
    own = script(src="/own.js")
    page = Head(own, htmx_version="2.0.11", load_styles=False).to_html()
    end = 'htmx.org@2.0.11"></script><script src="/own.js"></script></head>'
    assert page.endswith(end)
    assert '<script src="/h.js"></script>' in Head(htmx_path="/h.js").to_html()
    assert "htmx.org@2" in Head(htmx_enabled=True, load_styles=False).to_html()
    assert "htmx.org" not in Head(htmx_enabled=False, htmx_version="2").to_html()


@pytest.mark.parametrize("attrs", [{}, {"htmx_version": "4"}, {"htmx_path": "/p.js"}])
def test_htmx_is_loaded_once_if_the_head_and_the_body_ask_for_it(attrs: Any) -> None:
    """In 1.6, a head ignored it, so a finished page can have it in both places."""
    parts = Head(title="A", htmx_version="2.0.10"), Body("x", htmx_version="2.0.11")
    page = HtmlPage(*parts, lang="en", **attrs)
    for html in (page.to_html(), DarkTheme().use(page).to_html()):
        assert re.findall(r'<script src="([^"]*)', html) == [
            "https://unpkg.com/htmx.org@2.0.11"
        ]
        assert "<title>A</title>" in html and html.endswith("</script></body></html>")
    # The body can also turn it off, and the head can be in another page too
    is_off = Body("x", htmx_enabled=False)
    assert "htmx.org" not in HtmlPage(parts[0], is_off, **attrs).to_html()
    assert HtmlPage(parts[0], Body("x")).to_html().count("htmx.org@2.0.10") == 1


def test_theme_applies_to_the_content() -> None:
    theme = DarkTheme()
    page = HtmlPage(main("x"), theme=theme).to_html()
    assert page == HtmlPage(Head(theme=theme), Body(main("x"))).to_html()


@pytest.mark.parametrize(
    ("children", "attrs", "message"),
    [
        ([head(), "x"], {"title": "A"}, "its own Head, so write title there"),
        ([body("x")], {"htmx_path": "/x"}, "its own Body, so write htmx_path there"),
        ([Body("x"), "y"], {}, "its own Body, so write the rest of the content"),
        ([Head(), Head(), "y"], {}, "its own Head"),
    ],
)
def test_likely_mistakes(children: Any, attrs: Any, message: str) -> None:
    with pytest.raises(TypeError, match=message):
        HtmlPage(*children, **attrs)


def test_a_name_is_not_a_theme() -> None:
    create: Any = HtmlPage
    create_head: Any = Head
    for attrs, advice in (
        ({"theme": "label"}, "theme=LightTheme(look='label')."),
        ({"dark_theme": "label"}, "dark_theme=DarkTheme(look='label')."),
        ({"theme": "dark"}, "theme=LightTheme()."),
        ({"theme": LightTheme}, "theme=LightTheme()."),
    ):
        head = create_head(**attrs)
        for page in (create("x", **attrs), head, create(head, Body())):
            with pytest.raises(TypeError) as error:
                page.to_html()
            assert str(error.value).endswith(f"a theme, such as {advice}")
