from engine.rule import Reference


class PDA:
    """Pushdown automation for tracking valid paths through parsed grammar"""

    def __init__(self, rules: dict[str, object], start_rule: str) -> None:
        self.rules = rules
        self.stacks: list[list[object]] = [[Reference(start_rule)]]

    def _expand(self, stack: list[object]) -> list[list[object]]:
        """Expand the top grammar node into possible successor stacks."""
        