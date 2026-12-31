import argparse
import json

from pathlib import Path
from typing import Any
from llm_sdk import Small_LLM_Model
from engine import Parser
from generation import JSONRuleGenerator
from model import Model


def input_validation() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--functions_definition",
        default="data/input/functions_definition.json"
    )
    parser.add_argument(
        "--input",
        default="data/input/function_calling_tests.json"
    )
    parser.add_argument(
        "--output",
        default="data/output/function_calls.json"
    )

    return parser.parse_args()


def json_loader(arg: str) -> list[dict[str, Any]]:
    """Load a JSON input file."""
    with open(arg, encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    """Initialize and run grammar-constrained generation."""
    args = input_validation()

    try:
        functions = json_loader(args.functions_definition)
        prompts = json_loader(args.input)

        grammar_path = "data/rules/generated_rules.txt"

        JSONRuleGenerator().generate(
            args.functions_definition,
            grammar_path
        )

        parser = Parser(grammar_path)
        rule_dict = parser.parse_grammar()

        llm = Small_LLM_Model(device = 'cpu')
        caller = Model(llm, functions, rule_dict)

        Path(args.output).parent.mkdir(
            parents=True, exist_ok=True
        )

        caller.generate_json(prompts, args.output)

        print(f"Output saved to: {args.output}")
        print(f"Forced characters: {caller.forced_char_count}")

    except Exception as e:
        print(f"Error: {e}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()