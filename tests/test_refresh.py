"""Forms that change only some elements of the page."""

from typing import Any, cast

import pytest

from ludic.catalog.forms import Form
from ludic.html import input

CODE = "hx_on__before_on_load"
CODE_4 = "hx-on::after:request"  # htmx 4 has another event


def get_attrs(**attrs: Any) -> dict[str, Any]:
    return dict(Form(input(), **attrs).render().attrs)


def test_get_is_sent_while_typing() -> None:
    attrs = get_attrs(method="get", action="/orders", refresh=["results", "count"])
    assert attrs.pop(CODE).startswith('const ids = "#results,#count";')
    assert attrs.pop(CODE_4).startswith('const ids = "#results,#count";')
    assert attrs == {
        "method": "get",
        "action": "/orders",
        "hx_get": "/orders",
        "hx_target": "body",
        "hx_swap": "innerHTML show:window:top",
        "hx_sync": "this:replace",
        "hx_trigger": (
            "input delay:300ms, change target:"
            ":not(:not(select):not([type=radio]):not([type=checkbox])), submit"
        ),
        "hx_replace_url": "true",
    }


def test_the_trigger_can_be_read_by_both_versions() -> None:
    """A comma or a space ends ``target:``, and brackets after an event need eval."""
    first, choice, last = get_attrs(refresh=["a"])["hx_trigger"].split(", ")
    assert (first, last) == ("input delay:300ms", "submit")
    # Not "input" again, because htmx 2 uses only the first trigger for an event
    event, target = choice.split(" ")
    assert event == "change" and target.startswith("target:")


def test_post_is_sent_only_with_the_button() -> None:
    attrs = get_attrs(method="post", action=t"/orders/{1}", refresh=("form",))
    assert "hx_trigger" not in attrs and "hx_replace_url" not in attrs
    html = Form(
        input(), method="post", action=t"/orders/{1}", refresh=["form"]
    ).to_html()
    assert 'hx-post="/orders/1"' in html
    assert 'hx-on::before-on-load="const ids = &quot;#form&quot;;' in html
    assert 'hx-on::after:request="const ids = &quot;#form&quot;;' in html


def test_without_an_action_the_address_stays() -> None:
    # Ludic leaves empty attributes out, and htmx would not send the form
    assert get_attrs(method="post", refresh=["a"])["hx_post"] == "#"
    assert get_attrs(method="get", refresh=["a"])["hx_get"] == "?"
    assert get_attrs(refresh=["a"])["hx_get"] == "?"


def test_the_address_has_no_needless_character() -> None:
    # htmx 2 makes "/?&q=tea" of "?"
    code = get_attrs(method="get", refresh=["a"])["hx_on__config_request"]
    assert 'event.target === this && event.detail.path === "?"' in code
    assert "event.detail.path = location.origin + location.pathname;" in code
    for attrs in ({"action": "/orders"}, {"method": "post"}):
        assert "hx_on__config_request" not in get_attrs(refresh=["a"], **attrs)


def test_without_the_code_the_whole_page_is_replaced() -> None:
    """A Content-Security-Policy can block it, and then nothing must get lost."""
    attrs = get_attrs(method="post", refresh=["booking"])
    assert attrs["hx_target"] == "body"
    assert "hx_select" not in attrs and "hx_select_oob" not in attrs


def test_own_attributes_win() -> None:
    attrs = get_attrs(method="get", refresh=["a"], hx_trigger="submit", id="f")
    assert attrs["hx_trigger"] == "submit" and attrs["id"] == "f"


@pytest.mark.parametrize("refresh", [None, []])
def test_without_ids_nothing_changes(refresh: Any) -> None:
    expected = Form(input(), method="get", action="/").to_html()
    assert (
        Form(input(), method="get", action="/", refresh=refresh).to_html() == expected
    )
    assert "hx-" not in expected


def test_one_text_is_a_mistake() -> None:
    with pytest.raises(TypeError, match=r"refresh=\['results'\]"):
        Form(input(), refresh=cast(Any, "results")).to_html()


@pytest.mark.parametrize("name", [CODE, CODE_4])
def test_html_of_another_site_is_not_read(name: str) -> None:
    code = get_attrs(refresh=["a"])[name]
    check = code.index(".origin !== location.origin")
    assert check < code.index("event.preventDefault()") < code.index("location.assign(")
    # Nothing that the other site has sent decides before
    for text in ("innerHTML", "getAllResponseHeaders", "name in hx", "status <"):
        assert text not in code[:check]
    assert code.index("return location.assign(") < code.index("innerHTML")


def test_answer_without_an_address_is_from_this_page() -> None:
    # For example from a test. Without the base, new URL("") is an error
    attrs = get_attrs(refresh=["a"])
    assert "new URL(xhr.responseURL, location.href).origin" in attrs[CODE]
    assert "new URL(url, location.href).origin" in attrs[CODE_4]


def test_ids_with_other_characters() -> None:
    attrs = get_attrs(refresh=["user.name", "a:b", "7", "x-y_1č"])
    expected = r'"#user\\00002ename,#a\\00003ab,#\\000037,#x-y_1\u010d"'
    for name in (CODE, CODE_4):
        assert attrs[name].startswith(f"const ids = {expected};")


def test_ids_that_start_with_a_dash() -> None:
    attrs = get_attrs(refresh=["-1r", "-", "--", "-a", "a-1", "1-2"])
    expected = r'"#-\\000031r,#\\00002d,#--,#-a,#a-1,#\\000031-2"'
    for name in (CODE, CODE_4):
        assert attrs[name].startswith(f"const ids = {expected};")


def test_an_empty_id_is_a_mistake() -> None:
    for ids in ([""], ["results", ""]):
        with pytest.raises(ValueError, match="empty id"):
            Form(input(), refresh=ids).to_html()
