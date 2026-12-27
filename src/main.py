import sys
import argparse
import json

from llm_sdk import Small_LLM_Model
from engine import Parser
from generation import JSONRuleGenerator
from typing import Any

from model import Model


def input_validation() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--functions_definition",
        default= "data/input/functions_definition.json"
    )
    parser.add_argument(
        "--input",
        default = "data/input/function_calling_tests.json"
    )
    parser.add_argument(
        "--output",
        default = "data/output/function_calls.json"
    )
    return parser.parse_args()


# this has to change it has nothing to do with the updates in grammar and
automata


def json_loader(arg: str) -> list[dict[str, Any]]:
    with open(arg) as f:

        return json.load(f)


def main() -> None:
    args: argparse.Namespace = input_validation()
    for name, value in vars(args).items():
        print (name, value)
    try:
        functions = json_loader(args.functions_definition)
        prompts = json_loader(args.input)
        llm = Small_LLM_Model()
        caller = Model(llm, functions, prompts)
        JSONRuleGenerator().generate(args.functions_definition,
                          "data/rules/generated_rules.txt")
        parser = Parser("data/rules/generated_rules.txt")
        rule_dict = parser.parse_grammar()
        print("Parsed grammar rules:")
        for rule_name, rule in rule_dict.items():
            print(f"  {rule_name}: {rule}")
    except Exception as e:
        print(e)
        exit(1)

if __name__== '__main__':
    main()
