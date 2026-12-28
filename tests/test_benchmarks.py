import asyncio

import pytest

from benchmarks.__main__ import CASES as CASE_NAMES
from benchmarks.__main__ import check_same_content, normalize, start_worker
from benchmarks.check_output import random_outputs
from benchmarks.ludic_cases import CASES
from benchmarks.request import create_app, request


def test_case_names() -> None:
    assert tuple(CASES) == CASE_NAMES


@pytest.mark.parametrize("name", CASES)
def test_cases_render_the_same_page_every_time(name: str) -> None:
    html = CASES[name]().to_html()
    assert html == CASES[name]().to_html()
    assert len(normalize(html)) > 10


def test_django_renders_the_same_pages() -> None:
    # The settings of Django are global, so the pages are rendered in another process.
    results = {
        variant: start_worker(variant, list(CASE_NAMES), budget_ms=0, baseline=None)
        for variant in ("ludic", "django")
    }
    assert results["django"] is not None
    check_same_content(results)


def test_normalize_ignores_only_the_syntax() -> None:
    expected = normalize('<p class="a" id="b">x &amp; y</p> <input required>')
    assert normalize('<p id=b class=a>x & y</p>\n<input required=""/>') == expected
    assert normalize('<p id="b" class="a">x y</p><input required>') != expected
    assert normalize('<p id="b">x &amp; y</p><input required>') != expected


@pytest.mark.filterwarnings("ignore:The hrgroup element")
def test_random_trees_are_reproducible() -> None:
    assert list(random_outputs(50)) == list(random_outputs(50))


def test_requests_get_the_same_page_rendered_and_finished() -> None:
    async def check() -> None:
        app = await create_app()
        for name in CASES:
            rendered = await request(app, f"/ludic/{name}")
            assert b"</" in rendered
            assert await request(app, f"/static/{name}") == rendered

    asyncio.run(check())
