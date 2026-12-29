import json

from typing import Any
from llm_sdk import Small_LLM_Model
from engine.pda import PDA


class Model:
    """Generate grammar-constrained function calls."""

    def __init__(
        self,
        model: Small_LLM_Model,
        functions: list[dict[str, Any]],
        rules: dict[str, object],
    ) -> None:
        self.model = model
        self.functions = functions
        self.rules = rules

        self.system_prompt = """
        You are a helpful AI model that should predict the best
        function to answer a user prompt.

        You should provide the function and its parameters in JSON
        format, but not execute the function or provide its result.

        The expected output is a JSON object containing:
        - name: the name of the function to use.
        - parameters: the parameters to call the function with.

        Example 1:
        User: What is the sum of 2 and 3?
        Output:
        {
            "name": "fn_add_numbers",
            "parameters": {"a": 2.0, "b": 3.0}
        }

        Example 2:
        User: Reverse the string 'hello'
        Output:
        {
            "name": "fn_reverse_string",
            "parameters": {"s": "hello"}
        }

        Your main goal is to select the best-fit function for the
        prompt while taking into consideration the expected parameter
        types and the values provided in the prompt.

        Only select functions from the available function definitions.
        Return exactly one JSON object without additional text.
        """

    