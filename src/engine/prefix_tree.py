class PrefixNode:
    """Represent a character prefix in the vocabulary."""

    def __init__(self) -> None:
        self.children: dict[str, PrefixNode] = {}
        self.token_ids: list[int] = []


class PrefixTree:
    """Store tokens using shared character prefixes."""

    def __init__(self) -> None:
        self.root = PrefixNode()

    def insert(self, token: str, token_id: int) -> None:
        """Insert a token and associate its vocabulary ID."""
        if not token:
            return

        node = self.root

        for char in token:
            if char not in node.children:
                node.children[char] = PrefixNode()

            node = node.children[char]

        node.token_ids.append(token_id)