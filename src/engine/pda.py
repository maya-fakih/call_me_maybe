from engine.rule import Reference
from engine.rule.alternation import Alternation
from engine.rule.sequence import Sequence
from engine.rule.repetition import Repetition
from engine.rule.exclusion import Exclusion


class PDA:
    """Pushdown automation for tracking valid paths through parsed grammar"""

    def __init__(self, rules: dict[str, object], start_rule: str) -> None:
        self.rules = rules
        self.stacks: list[list[object]] = [[Reference(start_rule)]]

    def _expand(self, stack: list[object]) -> list[list[object]]:
        """Expand the top grammar node into possible successor stacks."""
        if not stack:
            return [stack]
        node = stack[-1]
        remaining = stack[:-1]

        if isinstance(node, Reference):
            return [remaining + [self.rules[node.rule_name]]]

        elif isinstance(node, Sequence):
            return [remaining + list(reversed(node.items))]

        elif isinstance(node, Alternation):
            return [remaining + [option] for option in node.options]

        elif isinstance(node, Repetition):
            possible_stacks = []

            if node.min_count == 0:
                possible_stacks.append(remaining)

            if node.max_count is None or node.max_count > 0:
                new_min = max(0, node.min_count - 1)
                new_max = (None if node.max_count is None else node.max_count - 1)
                repetition = Repetition(node.item, new_min, new_max)
                possible_stacks.append(remaining + [repetition, node.item])

            return possible_stacks

        elif isinstance(node, str) and node == "":
            return [remaining]

        return [stack]