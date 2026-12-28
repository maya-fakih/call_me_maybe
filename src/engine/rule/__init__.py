from .sequence import Sequence
from .alternation import Alternation
from .reference import Reference
from .repetition import Repetition
from .exclusion import Exclusion
from .wildcard import WildCard

RuleNode = WildCard | str | Sequence | Alternation | Reference | Repetition | Exclusion
