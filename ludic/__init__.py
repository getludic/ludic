import sys

from ludic.attrs import Attrs, GlobalAttrs, NoAttrs
from ludic.checks import check_attributes
from ludic.compiler import compiled
from ludic.components import Block, Component, ComponentStrict, Inline
from ludic.elements import Blank

check_attributes(sys.flags.dev_mode)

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
