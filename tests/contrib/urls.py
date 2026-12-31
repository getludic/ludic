"""The pages for ``test_django_styles.py``."""

from typing import Any

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import path

from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.contrib.django import LudicResponse
from ludic.html import div
from ludic.styles.themes import DarkTheme, LightTheme
from ludic.styles.types import Size


def page(**attrs: Any) -> HtmlPage:
    return HtmlPage(Head(**attrs), Body("Hi"), lang="en")


def index(request: HttpRequest) -> LudicResponse:
    return LudicResponse(page())


async def async_index(request: HttpRequest) -> LudicResponse:
    return LudicResponse(page())


def by_hand(request: HttpRequest) -> LudicResponse:
    return LudicResponse(div(page().to_html()))


def inline(request: HttpRequest) -> LudicResponse:
    return LudicResponse(page(styles_url=""))


def changed(request: HttpRequest) -> LudicResponse:
    return LudicResponse(page(theme=LightTheme(measure=Size(7, "ch"))))


def dark(request: HttpRequest) -> LudicResponse:
    return LudicResponse(page(dark_theme=DarkTheme()))


def data(request: HttpRequest) -> JsonResponse:
    return JsonResponse({"a": 1})


def fails(request: HttpRequest) -> HttpResponse:
    raise RuntimeError


def not_found(request: HttpRequest, exception: Exception) -> LudicResponse:
    return LudicResponse(page(), status=404)


def failed(request: HttpRequest) -> LudicResponse:
    return LudicResponse(page(), status=500)


urlpatterns = [
    path("", index),
    path("async", async_index),
    path("by-hand", by_hand),
    path("inline", inline),
    path("changed", changed),
    path("dark", dark),
    path("data", data),
    path("fails", fails),
]
handler404 = not_found
handler500 = failed
