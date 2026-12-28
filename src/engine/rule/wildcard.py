from dataclasses import dataclass

@dataclass
class WildCard:
    """
    a wildcard is a rule that matches any type of character rule set
    for now it will only match single character any char
    we can use this + exclusion to create more complex rules
    """