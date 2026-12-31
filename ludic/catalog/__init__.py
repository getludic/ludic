"""A collection of Ludic components.

All of them are here under one name, and also in their modules:

    from ludic import catalog as c

    c.Table(c.TableHead("Name", "Age"), c.TableRow("Ann", 42))

The first name used after ``c.`` loads the whole catalog, so its styles are in every
page. An application that imports only from ``ludic.catalog.tables`` and other modules
has only their styles.

Any contributor is welcome to add new ones. It also serves as showcase of possible
implementations.
"""

import sys
from importlib.util import find_spec
from typing import TYPE_CHECKING, Any

# these need to be imported as they load important styling options
from . import layouts, pages  # noqa

if TYPE_CHECKING:
    from ._names import *  # noqa: F403
else:  # Checkers would think that every name exists

    def __getattr__(name: str) -> Any:
        # Python asks also for a module, as in ``from ludic.catalog import tables``
        if name[0] != "_" and not find_spec(f"{__name__}.{name}"):
            from . import _names

            if hasattr(_names, name):
                globals().update(_get_names())
                return getattr(_names, name)
        raise AttributeError(
            f"module {__name__!r} has no attribute {name!r}",
            name=name,
            obj=sys.modules[__name__],
        )


def _get_names() -> dict[str, Any]:
    from . import _names

    return {name: value for name, value in vars(_names).items() if name[0] != "_"}


def __dir__() -> list[str]:
    return sorted({*globals(), *_get_names()})
