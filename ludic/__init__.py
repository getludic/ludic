import sys
from typing import TYPE_CHECKING

from ludic.attrs import Attrs, GlobalAttrs, NoAttrs
from ludic.checks import IS_PYTEST, check_attributes
from ludic.compiler import compiled
from ludic.components import Block, Component, ComponentStrict, Inline
from ludic.elements import Blank

check_attributes(sys.flags.dev_mode or IS_PYTEST)

__all__ = (
    "Attrs",
    "GlobalAttrs",
    "NoAttrs",
    "Block",
    "Component",
    "ComponentStrict",
    "Inline",
    "Blank",
    "compiled",
)

__version__: str

if not TYPE_CHECKING:  # Checkers would think that every name exists

    def __getattr__(name: str) -> str:
        if name == "__version__":
            # The import would be slower with it at the top
            from importlib.metadata import PackageNotFoundError, version

            try:
                return version(__name__)
            except PackageNotFoundError:  # Only copied, for example by PyInstaller
                pass
        raise AttributeError(
            f"module {__name__!r} has no attribute {name!r}",
            name=name,
            obj=sys.modules[__name__],
        )
