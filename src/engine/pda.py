from numpy import char
from sympy import use
import random
import string

from engine.rule import Reference
from engine.rule.alternation import Alternation
from engine.rule.sequence import Sequence
from engine.rule.repetition import Repetition
from engine.rule.exclusion import Exclusion
from engine.rule.wildcard import WildCard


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
                new_max = (
                    (None if node.max_count is None else node.max_count - 1)
                )
                repetition = Repetition(node.item, new_min, new_max)
                possible_stacks.append(remaining + [repetition, node.item])

            return possible_stacks

        elif isinstance(node, str) and node == "":
            return [remaining]

        return [stack]

    def _resolve(self, stacks: list[list[object]]) -> list[list[object]]:
        """Expand stacks till their top nodes are small enough to be matched"""
        pending = list(stacks)
        resolved = []
        # to track duplicate stacks and avoiding infinite grammar loops
        seen = set()
        while pending:
            stack = pending.pop()
            # to avoid exploring identical states, like A -> B -> A, we can
            # use a set to track visited stacks
            # repr is a representation of the stack as a string so we can add it to a set and check dups
            key = repr(stack)
            if key in seen:
                continue
            seen.add(key)

            if not stack:
                resolved.append(stack)
                continue
            node = stack[-1]
            if isinstance(node, Exclusion):
                resolved.append(stack)
            elif isinstance(node, str) and node:
                resolved.append(stack)
            elif isinstance(node, WildCard):
                resolved.append(stack)
            else:
                pending.extend(self._expand(stack))
        return resolved

    def _matches_char(self, node: object, char: str) -> bool:
        """Check whether a character satisfies a character rule."""
        if len(char) != 1:
            return False

        if isinstance(node, str):
            return node == char

        if isinstance(node, WildCard):
            return True

        elif isinstance(node, Reference):
            return self._matches_char(
                self.rules[node.rule_name], char
            )

        # recursively check the options in an alternation
        elif isinstance(node, Alternation):
            return any(
                self._matches_char(option, char)
                for option in node.options
            )
        # recursively check the items in the base, and verify it is not in exclusion
        elif isinstance(node, Exclusion):
            return self._matches_char(node.base, char) and not any(
                self._matches_char(item, char)
                for item in node.excluded
            )

        raise ValueError("Unsupported character rule")

    def _consume_char(self, stacks: list[list[object]], char: str) -> list[list[object]]:
        """Consume a character and retain compatible grammar paths."""
        successors = []

        if len(char) != 1:
            return successors

        for stack in stacks:
            if not stack:
                continue

            node = stack[-1]
            remaining = stack[:-1]

            # Character-level rules consume exactly one character.
            if isinstance(node, Exclusion) or isinstance(node, WildCard):
                if self._matches_char(node, char):
                    successors.append(remaining)

            # Preserve the unconsumed characters of literal strings.
            elif isinstance(node, str) and node.startswith(char):
                suffix = node[1:]
                successors.append(
                    remaining + list(reversed(suffix))
                )

        return successors

    def _simulate_token(self, token: str) -> list[list[object]]:
        """Simulate token consumption without modifying the PDA state"""
        stacks = self.stacks
        # for each token we shall check it against consume char
        # consume char is being sent stacks which is a local copy,
        # we update it when calling consume char
        for c in token:
            stacks = self._consume_char(self._resolve(stacks), c)
            if not stacks:
                return []
        return stacks

    # when to stop generating? 
    def is_complete(self) -> bool:
        """"check that at least one grammar path is complete"""
        # this isnt an indication of fully generated files
        # it only shows that we have one path that is complete based on grammar
        return any(not stack for stack in self._resolve(self.stacks))

    def force_char(self) -> str:
        """Select an admissible character from the current grammar state."""
        resolved = self._resolve(self.stacks)

        for stack in resolved:
            if not stack:
                continue

            node = stack[-1]

            if isinstance(node, str):
                return node[0]

            if isinstance(node, (Exclusion, WildCard)):
                candidates = list(string.printable)
                random.shuffle(candidates)

                for char in candidates:
                    if self._matches_char(node, char):
                        return char

        raise RuntimeError("No admissible character found")