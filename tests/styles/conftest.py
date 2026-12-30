from collections.abc import Iterator
from unittest.mock import patch

import pytest

from ludic.components import COMPONENT_REGISTRY


@pytest.fixture(autouse=True)
def only_own_components(request: pytest.FixtureRequest) -> Iterator[None]:
    """Load only the components of Ludic and of the module, and forget new ones.

    Pytest imports all tests before the first one, also components with a ``.card``.
    """
    modules = "ludic.", f"{request.module.__name__}."
    components = {
        name: [x for x in classes if f"{x.__module__}.".startswith(modules)]
        for name, classes in COMPONENT_REGISTRY.items()
    }
    with (
        patch.dict(COMPONENT_REGISTRY, components, clear=True),
        # Its key has only the number of the components
        patch("ludic.styles.collect.GLOBAL_STYLES_CACHE", []),
    ):
        yield
