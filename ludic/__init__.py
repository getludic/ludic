import sys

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
