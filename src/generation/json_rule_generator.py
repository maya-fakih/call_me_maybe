import json

from pydantic import TypeAdapter
from generation.rule_generator import RuleGenerator
from generation.input_format import FunctionDefinition
from debug import log

class JSONRuleGenerator(RuleGenerator):
    """Generate JSON grammar rules from function definitions."""

    TYPE_TO_RULE = {
        "string": "string",
        "integer": "integer",
        "number": "float",
        "boolean": "boolean",
    }

    BASE_RULES_PATH = "data/rules/json_rules.txt"

    def generate(self, input_path: str, output_path: str):
        """Combine static JSON rules and generated function-specific rules."""
        with open(self.BASE_RULES_PATH, "r") as f:
            base_rules = f.read()
        with open(input_path, "r") as f:
            data = json.load(f)
        functions = TypeAdapter(
            list[FunctionDefinition]
        ).validate_python(data)
        rules = [base_rules.rstrip()]
        for fn in functions:
            rules.append(self._build_params_rule(fn))
            rules.append(self._build_call_rule(fn))
        rules.append(self._build_root_rule(functions))
        with open(output_path, "w") as f:
            f.write("\n".join(rules) + "\n")
        log("generated rules from json")

    def _build_params_rule(self, fn: FunctionDefinition) -> str:
        """Build a grammar rule for a function's parameter object."""
        members = []
        for name, spec in fn.parameters.items():
            rule = self.TYPE_TO_RULE[spec["type"]]
            # special case regex string
            # defining a regex string type that way we ensure it
            # doesnt allow repetative spacing to avoid loops and incorrect syntax
            if spec["type"] == "string" and name == "regex":
                rule = "regex_string"
            members.append(f'"\\"{name}\\"" WS ":" WS {rule}')
        body = ' WS "," WS '.join(members)
        log("generated all param rules")
        return f'params_{fn.name} := "{{" WS {body} WS "}}"'

    def _build_call_rule(self, fn: FunctionDefinition) -> str:
        """Build a grammar rule for a complete function call."""
        log(f"built call log of name: {fn.name}")
        return (
            f'call_{fn.name} := "{{" WS '
            f'"\\"name\\"" WS ":" WS "\\"{fn.name}\\"" WS "," WS '
            f'"\\"parameters\\"" WS ":" WS params_{fn.name} WS "}}"'
        )

    def _build_root_rule(self, functions: list[FunctionDefinition]) -> str:
        """Build the root rule allowing any defined function call."""
        calls = [f"call_{fn.name}" for fn in functions]
        return "call := " + " | ".join(calls)

