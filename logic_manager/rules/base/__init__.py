"""Abstract base classes every rule inherits from."""

from .rule import Rule
from .label_rule import LabelRule
from .flag_rule import FlagRule

__all__ = ["Rule", "LabelRule", "FlagRule"]
