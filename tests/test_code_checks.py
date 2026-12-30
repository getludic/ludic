"""Tests of the warnings about values in JavaScript and CSS."""

import json
import warnings
from collections.abc import Callable, Iterator
from functools import partial
from typing import Any, override

import pytest

from ludic import Component, GlobalAttrs
from ludic.checks import CodeWarning, check_attributes
from ludic.html import a, button, div, iframe, script, style
from ludic.styles import from_components
from ludic.styles.themes import LightTheme
from ludic.types import AnyChildren, JavaScript, Safe

anydiv: Any = div
anystyle: Any = style


@pytest.fixture(autouse=True)
def checks(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Pages in other tests would collect the wrong styles of components from here
    monkeypatch.setattr("ludic.components.COMPONENT_REGISTRY", {})
    monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", [])
    check_attributes()
    yield
    check_attributes(False)


def get_warnings(create: Callable[[], Any]) -> list[warnings.WarningMessage]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        create().to_html()
    return [item for item in caught if item.category is CodeWarning]


def get_all_messages(create: Callable[[], Any]) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        create()
    return [f"{item.category.__name__}: {item.message}" for item in caught]


def create_component(styles: Any) -> Any:
    return type("Card", (Component,), {"styles": styles, "__module__": __name__})


DATA = json.dumps({"a": [1]})
TWO = "red; top: 0"


@pytest.mark.parametrize(
    ("create", "message"),
    [
        (lambda: script(t"let a = {DATA}"), "script: A text with JSON"),
        (lambda: script([t"let a = {DATA}"]), "script: A text with JSON"),
        (lambda: script(t"let a = {'[1]'}"), "without json.dumps"),
        (lambda: anydiv(x_data=t"{DATA}"), "div: A text with JSON"),
        (lambda: div(hx_vals=t"{DATA}"), "div: A text with JSON"),
        (lambda: anydiv(attrs={"@click": t"f({DATA})"}), "A text with JSON"),
        (lambda: anydiv(dataset={"hx-vals": t"{DATA}"}), "A text with JSON"),
        (lambda: button(on_click=t"{Safe('go()')}"), "button: Safe in JavaScript"),
        (lambda: button(on_click=t"{'go()'}"), "button: A text is a string"),
        (lambda: anydiv(on_click=[t"{'go()'}"]), "this code does nothing"),
        (lambda: anydiv(hx_on={"click": t" {'go()'}; "}), "this code does nothing"),
        (lambda: anydiv(attrs={"x-init": t"{'go()'}"}), "this code does nothing"),
        (lambda: script(t"{'go()'}"), "script: A text is a string"),
        (lambda: script(t"{t'{"go()"}'}"), "script: A text is a string"),
        (lambda: script(t"{'go'}({'a'})"), "script: A text in JavaScript is a string"),
        (lambda: script(t"let a = {'go'} ?.(1)"), "cannot be called"),
        (lambda: anydiv(attrs={"@click": t"{'open'} = true"}), "called, changed"),
        *[
            (create, "Pass True, False or None itself")
            for create in (
                lambda: script(t"let a = {json.dumps(False)}"),
                lambda: anydiv(x_data=t"{{ open: {str(False).lower()} }}"),
                lambda: div(hx_vals=t'{{"a": {"null"}}}'),
                lambda: anydiv(on_click=[t"f({'undefined'})", "g()"]),
            )
        ],
        (lambda: script(t"let a = {json.dumps('Bob')}"), "without json.dumps"),
        (lambda: script(t"let a = [{'1, 2'}]"), "Pass the list itself"),
        (lambda: script(t"let a = [{'"a","b"'}]"), "Pass the list itself"),
        (lambda: script(t"let a = [{'1,2,3'}]"), "Pass the list itself"),
        *[
            (create, "Mark a name that you wrote as JavaScript(...)")
            for create in (
                lambda: button(on_click=t"load_{'home'}()"),
                lambda: button(on_click=t"{'home'}_load()"),
                lambda: script(t"const {'a'} = 1"),
                lambda: script(t"function {'a'}() {{}}"),
                lambda: button(on_click=t"{'dialog'}.showModal()"),
                lambda: button(on_click=t"{'dialog'}?.close()"),
                lambda: anydiv(x_model=t"form.{'name'}"),
            )
        ],
        *[
            (lambda name=name: anydiv(attrs={name: t"{'open'}"}), "does nothing")
            for name in ("x-data", "x-show", "x-if", "x-model.lazy", "x-for")
        ],
        *[
            (lambda value=value: anydiv(attrs={":class": value}), "is always true")
            for value in (
                {"active": "open", "big": JavaScript("open")},
                {"active": t"open"},
                t"{ {'active': 'open'} }",
                t"{{active: {'open'}}}",
            )
        ],
        (lambda: anydiv(x_bind={":class": {"a": "b"}}), "is always true"),
        (lambda: anydiv(x_bind={"@click": t"f({'true'})"}), "Pass True"),
        (lambda: script(t"/^{'[0-9]+'}$/.test(a)"), "Mark a pattern"),
        (lambda: script(t"/^[{'\\d'}]$/.test(a)"), "Mark a pattern"),
        *[
            (lambda value=value: anydiv(x_data=value), "under the key 'init'")
            for value in (
                {"init": "go()"},
                t"{ {'init': 'go()'} }",
                t"{{...{ {'init': 'go()'} }}}",
                t"{{init: {'go()'}}}",
                t"{{'init': '{'go()'}'}}",
            )
        ],
        (lambda: anydiv(style=t"color: {None}"), "None has no meaning"),
        (lambda: style(t"p {{ font: {['Arial']} }}"), "list has no meaning"),
        (lambda: style(t"p {{ { {'a': 1} } }}"), "dict has no meaning"),
        (lambda: style(t".{'1/2'} {{}}"), "'1/2' is not one value"),
        (lambda: style(t"p {{ color: re{'d;x'} }} b {{}}"), "'d;x' is not one"),
        *[
            (create, "this code does nothing")
            for create in (
                lambda: button(on_click=t"track(); {'go()'}"),
                lambda: button(on_click=t"{'go()'}; track()"),
                lambda: button(on_click=t"if (ok) {{ {'go()'} }}"),
                lambda: button(on_click=t"if (ok) {'go()'}"),
                lambda: anydiv(hx_on={"click": t"track(); {'go()'}"}),
                lambda: anydiv(attrs={"@click": t"track(); {'go()'}"}),
                lambda: script("track();", t"{'go()'}"),
                lambda: script(t"a = 1\n{'go()'}\nb = 2"),
                lambda: script(t"f()\n  {'go()'}\n"),
            )
        ],
        (lambda: iframe(srcdoc=t"<p>{div('a')!s}</p>{str(div('a'))}"), "Pass the elem"),
        (lambda: script("f('", t"{'a'}", "', ", t"{'{}'}", ")"), "with JSON"),
        (lambda: button(on_click=t"window.{'go'}()"), "next to a dot"),
        (lambda: anydiv(x_show=t"$store.{'a'}"), "next to a dot"),
        (lambda: anydiv(style={"color": TWO}), "div: 'red; top: 0' is not one value"),
        (lambda: anydiv(style={TWO: "red"}), "is not one value or name"),
        (lambda: anydiv(style=t"color: {TWO}"), "is not one value"),
        (lambda: anydiv(style={"color": t"{TWO}"}), "is not one value"),
        (lambda: style({"p": {"color": TWO}}), "style: 'red; top: 0'"),
        (lambda: anystyle({"@media x": {"p": {"b": {"color": TWO}}}}), "not one value"),
        (lambda: style({("p", "b {"): {"color": "red"}}), "'b {' is not one value"),
        (lambda: style(t"p {{ color: {TWO} }}"), "is not one value"),
        (lambda: style(t"{'a: b'}"), "mark CSS that you wrote as Safe"),
        (lambda: a("a", href="javascript:go()"), "a: The address 'javascript:go()'"),
        (lambda: a("a", attrs={"href": t"javascript:go({1})"}), "event such as on_"),
        (lambda: anydiv(attrs={":href": t"{'javascript:go()'}"}), "would run a script"),
        (lambda: anydiv(x_bind={"href": "javascript:go()"}), "would run a script"),
        (lambda: button(hx_confirm=t"{'js:go()'}"), "runs 'hx-confirm' that starts"),
    ],
)
def test_warnings(create: Callable[[], Any], message: str) -> None:
    (warning,) = get_warnings(create)
    assert message in str(warning.message)
    assert warning.filename == __file__


@pytest.mark.parametrize(
    "create",
    [
        lambda: script(t"let a = {json.loads(DATA)}, b = '{DATA}'"),
        lambda: script(t"let a = {'[x'} + {JavaScript('b')} + {'1'} + {'{}x'}"),
        lambda: script(DATA),
        lambda: script(t"{DATA}", type="text/template"),
        lambda: div(hx_vals={"a": 1}, title=t"{DATA} {Safe('a')}"),
        lambda: button(on_click=t"go({'a'})"),
        lambda: button(on_click=t"{JavaScript('go')}({'a'}); f({'b'}.length)"),
        lambda: button(on_click=t"{''}"),
        lambda: button(on_click=t"track(); {''}; track(); {None}"),
        lambda: script(t"{'use strict'}; f()"),
        lambda: script(t"f(\n  {'a'},\n  {'b'}\n)\nreturn\n{'c'}\n"),
        lambda: script(t"a =\n{'a'}\nb = c +\n{'b'}\n{{}}; `${{ {'a'} }}`; f(`{'b'}`)"),
        lambda: anydiv(x_text=t"a; {'b'}", attrs={":title": t"a\n{'b'}"}),
        lambda: iframe(srcdoc=t"<p>{div('a')}</p>"),
        lambda: iframe(srcdoc=str(div("a"))),
        lambda: button(on_click=t"'{'go'}'('.{'a'}'); f(...{'ab'})"),
        lambda: anydiv(x_text=t"{'a'}", attrs={":title": t"{'a'}"}),
        lambda: anydiv(x_data={"a": t"{DATA}", "b": [t"{Safe('a')}"]}),
        lambda: script(t"{'a'}", type="application/json"),
        lambda: script(t"go({1}.{JavaScript('a')})"),
        lambda: script(t"return{'x'}; a = {'x'}.length + {'x'}?.trim(); {'x'} in a"),
        lambda: script(t"f({'Hi, Bob'}, {'1,234'}, {'1,5'}, {'12'}, {'trueish'})"),
        lambda: script(t"{'a'} == b; {'a'} === b; {'a'} != b"),
        lambda: script(t"f({True}, {None}, {[1, 2]}, {'true'!s})"),
        lambda: script(t"/^{'a.b'}$/.test(a); '{'[0-9]+'}'; f({'[0-9]+'})"),
        lambda: script("save(", t"{'a'}", ")"),
        lambda: anydiv(on_click=["save(", t"{'a'}", ")"]),
        lambda: anydiv(x_html=t"{'<b>'}", x_init=t"a = {'b'}"),
        lambda: anydiv(attrs={":class": {"a": True, "b": JavaScript("open")}}),
        lambda: anydiv(attrs={":class": t"open ? {'a'} : {'b'}"}),
        lambda: anydiv(x_data={"init": JavaScript("() => 1"), "form": {"init": "a"}}),
        lambda: anydiv(x_data=t"{{form: { {'init': 'a'} }}}"),
        lambda: anydiv(x_bind={"title": "true", "@click": t"f({'a'})"}),
        lambda: style(t".a-{'b'}, #{'c'} {{ width: {'1.5'}px; top: {'50%'} }}"),
        lambda: style(t".w-{'1/2'} b, #u-{'a b'}.c-{'1:2'} {{ top: 0 }}"),
        lambda: anystyle({t".w-{'1/2'}": {"top": 0}, t"#{'a b'}": {}}),
        lambda: style(t"{'.card'}__title {{ color: {'#ff0000'}80 }}"),
        lambda: anydiv(style={"color": Safe(TWO), "top": 1, "left": None}),
        lambda: anydiv(style=t"color: {'red'}; font: {'"A;b", serif'}; {Safe(TWO)}"),
        lambda: style(t"p {{ content: '{TWO}'; width: calc(1px /{'2'}) }}"),
        lambda: style({".md\\:a": {"color": "red"}, "@media (1px<width)": {}}),
        lambda: style(lambda theme: {"p": {"color": "red"}}, theme=LightTheme()),
        lambda: iframe(srcdoc=t"<b>{TWO}</b>"),
        lambda: a("a", href="javascript:void(0)", title="javascript:go()"),
        lambda: a("a", href=JavaScript("javascript:go()")),
        lambda: anydiv(href=t"/a/{1}", data=None, src=None),
        lambda: button(hx_confirm=t"js:ask({'a'})", hx_get=t"/{'js:a'}"),
        lambda: anydiv(attrs={":href": t"{'/a'}", "x-bind:src": t"'/{'a'}'"}),
        lambda: style.load(),
    ],
)
def test_no_false_alarms(create: Callable[[], Any]) -> None:
    assert not get_warnings(create)


def test_component_passes_attributes_on() -> None:
    class Link(Component[AnyChildren, GlobalAttrs]):
        @override
        def render(self) -> a:
            return a(*self.children, **self.attrs_for(a))

    create: Any = lambda: Link("x", style={"color": TWO})  # noqa: E731
    assert len(get_warnings(create)) == 1


def test_nothing_runs_when_the_checks_are_off() -> None:
    check_attributes(False)
    assert not get_warnings(lambda: script(t"let a = {DATA}"))


def test_error_comes_when_the_element_is_rendered() -> None:
    element = div(hx_vals=t"{float('nan')}")
    with pytest.raises(ValueError, match="JSON"):
        element.to_html()


@pytest.mark.parametrize(
    ("styles", "message"),
    [
        ({".a": {"color": TWO}}, "CodeWarning: 'red; top: 0' is not one value"),
        ({".a": {"&:hover": TWO}}, "StyleWarning: '&:hover' got the text"),
        ({".a": {"&:hover": f"color: {TWO}"}}, "StyleWarning: '&:hover' got the text"),
        ({"color": TWO}, "StyleWarning: 'color' has no selector"),
        ({"color": t"{TWO}"}, "Write {'.name': {'color': ...}}"),
        ({"@media print": {"color": TWO}}, "StyleWarning: 'color' has no selector"),
        ({"@font-face": {"src": TWO}}, "CodeWarning: 'red; top: 0' is not one value"),
        ({".a": {t"{':hover'}": {"top": 0}}}, "CodeWarning: ':hover' is not one value"),
        ({t"a{'b'}": {t":hover": {"top": 0}}}, "StyleWarning: ':hover' inside of 'ab'"),
        ({".a": {"width": "5"}}, "StyleWarning: width='5' has no unit"),
        ({".a": {"color": ["a;", "b"]}}, "StyleWarning: color=['a;', 'b'] is a list"),
    ],
)
def test_one_mistake_in_styles_is_one_warning(styles: Any, message: str) -> None:
    for create in (
        lambda: style(styles),
        lambda: style(from_components(create_component(styles))),
        lambda: style(from_components(create_component(style.use(lambda _: styles)))),
        lambda: style(from_components(create_component(style.use(styles)))),
    ):
        (found,) = get_all_messages(create)
        found = found.replace("Card.styles: ", "").replace("style: ", "")
        assert message in found


def test_one_mistake_in_the_attribute_style_is_one_warning() -> None:
    for styles, name in (
        ({"color": TWO}, "CodeWarning"),
        ({"&:hover": TWO}, "StyleWarning"),
        ({"&:hover": {"color": TWO}}, "StyleWarning"),
    ):
        (found,) = get_all_messages(partial(anydiv, style=styles))
        assert found.startswith(name)


@pytest.mark.parametrize(
    "styles",
    [
        {t".user-{'a, b'}": {t"&-{'&'}": {"top": 0}, t"&:{'hover'}": {"top": 0}}},
        {(t".a-{'{'}", "p"): {"color": Safe(TWO), "width": t"{5}px"}},
        {t"@media {'print'}": {".a": {t"--{'a b'}": JavaScript("a"), "top": None}}},
        {Safe("a:hover, b"): {Safe("&:hover"): {"width": Safe("1px; top: 0")}}},
    ],
)
def test_marked_code_and_tstrings_in_styles_have_no_warning(styles: Any) -> None:
    card = create_component(styles)
    for create in (lambda: style(styles), lambda: from_components(card)):
        assert get_all_messages(create) == []
