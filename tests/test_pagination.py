"""Links to the pages of a long list."""

import re
import sys
from typing import Any

import pytest
from starlette.datastructures import URL

from ludic.catalog.navigation import Pagination


def get_texts(page: int, pages: int) -> str:
    html = Pagination(page=page, pages=pages, url="/").to_html()
    current = re.sub(r'<a [^>]*aria-current="page"[^>]*>(.*?)</a>', r" [\1] ", html)
    return " ".join(re.sub("<[^>]+>", " ", current).split())


@pytest.mark.parametrize(
    ("page", "pages", "expected"),
    [
        (1, 2, "[1] 2 Next"),
        (2, 2, "Previous 1 [2]"),
        (2, 3, "Previous 1 [2] 3 Next"),
        # A few pages are all there
        (1, 7, "[1] 2 3 4 5 6 7 Next"),
        (4, 7, "Previous 1 2 3 [4] 5 6 7 Next"),
        (1, 8, "[1] 2 … 8 Next"),
        (1, 20, "[1] 2 … 20 Next"),
        (3, 20, "Previous 1 2 [3] 4 … 20 Next"),
        (4, 20, "Previous 1 2 3 [4] 5 … 20 Next"),
        (5, 20, "Previous 1 … 4 [5] 6 … 20 Next"),
        (17, 20, "Previous 1 … 16 [17] 18 19 20 Next"),
        (20, 20, "Previous 1 … 19 [20]"),
        # A page that does not exist
        (0, 3, "[1] 2 3 Next"),
        (9, 3, "Previous 1 2 [3]"),
    ],
)
def test_pages(page: int, pages: int, expected: str) -> None:
    assert get_texts(page, pages) == expected


@pytest.mark.parametrize("pages", [0, 1])
def test_nothing_with_one_page(pages: int) -> None:
    assert Pagination(page=1, pages=pages, url="/").to_html() == ""


def test_addresses_keep_the_filters() -> None:
    url = URL("https://a.b/orders?q=a%26b&page=2&sort=-date#x")
    html = Pagination(page=2, pages=3, url=url).to_html()
    assert re.findall('href="([^"]*)"', html) == [
        f"/orders?q=a%26b&amp;sort=-date&amp;page={page}" for page in (1, 1, 2, 3, 3)
    ]
    assert html.count('aria-current="page"') == 1
    assert html.count('rel="prev"') == html.count('rel="next"') == 1


def test_words() -> None:
    assert (
        Pagination(page=1, pages=2, url="/")
        .to_html()
        .startswith('<nav aria-label="Pages">')
    )
    element = Pagination(
        page=2,
        pages=3,
        url="/",
        previous="Zpět",
        next=t"Další {1}",
        aria_label="Stránky",
        id="pages",
    )
    html = element.to_html()
    assert html.startswith("<nav ")
    assert 'aria-label="Stránky"' in html
    assert 'id="pages"' in html
    assert ">Zpět</a>" in html
    assert ">Další 1</a>" in html
    assert element.to_html() == html


def test_numbers_from_an_address() -> None:
    expected = Pagination(page=2, pages=7, url="/").to_html()
    assert Pagination(page="2", pages="7", url="/").to_html() == expected
    assert Pagination(page="2", pages=7.0, url="/").to_html() == expected  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    for wrong in ("two", "", "2.5", 2.5, float("inf")):
        with pytest.raises(ValueError, match=r"Pagination got pages=.*It can be a num"):
            Pagination(page=1, pages=wrong, url="/").to_html()  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]


BIG = 2**53 + 1  # A float cannot be this number


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (BIG, 7),
        (str(BIG), 7),
        (10**400, 7),
        ("9" * (sys.int_info.default_max_str_digits + 1), 7),
        (" 3 ", 3),
        ("-" + "9" * (sys.int_info.default_max_str_digits + 1), 1),
        (-BIG, 1),
        ("-1", 1),
        ("x", 1),
        ("", 1),
        ("2.5", 1),
        ("inf", 1),
        ("²", 1),
    ],
    ids=lambda value: str(value)[:9],
)
def test_a_visitor_can_write_any_page(page: int | str, expected: int) -> None:
    html = Pagination(page=page, pages=7, url=f"/?page={page!s:.9}").to_html()
    assert html == Pagination(page=expected, pages=7, url="/").to_html()


def test_a_mistake_of_the_developer_is_an_error() -> None:
    wrong: Any
    for wrong in (2.5, [2], (), float("nan"), float("inf"), b"2", t"2"):
        with pytest.raises(ValueError, match=r"Pagination got page=.*It can be a num"):
            Pagination(page=wrong, pages=7, url="/").to_html()  # ty: ignore[invalid-argument-type]
    for wrong in ("x", "", "2.5", [7]):
        with pytest.raises(ValueError, match=r"Pagination got pages="):
            Pagination(page="x", pages=wrong, url="/").to_html()  # ty: ignore[invalid-argument-type]
    assert Pagination(page=1, pages=BIG, url="/").to_html().count(str(BIG)) == 2


def test_what_it_needs() -> None:
    create: Any = Pagination
    given = {"page": 2, "pages": 7, "url": "/"}
    for name in given:
        for wrong in ({**given, name: None}, {k: given[k] for k in given if k != name}):
            with pytest.raises(TypeError, match=r"such as Pagination\(page=2, pages"):
                create(**wrong).to_html()
