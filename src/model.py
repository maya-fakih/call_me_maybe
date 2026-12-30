import json

from typing import Any
from llm_sdk import Small_LLM_Model
from engine.pda import PDA
from debug import log
from engine.prefix_tree import PrefixTree, PrefixNode
from time import perf_counter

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
        self.forced_char_count = 0
        self.prefix_tree: PrefixTree | None = None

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

    def _build_prefix_tree(self, vocab_size: int) -> None:
        """Build the prefix tree from the model vocabulary"""
        tree = PrefixTree()
        for token_id in range(vocab_size):
            token = self.model.decode([token_id])
            tree.insert(token, token_id)
        self.prefix_tree = tree

    def generate_json(self, prompts: list[dict[str, Any]], output_file: str) -> None:
        """Generate function calls and save them in a json file"""
        results = []

        for item in prompts:
            prompt = item['prompt']
            response = self.generate_response(prompt)
            results.append(
                {
                    "prompt": prompt,
                    **response
                }
            )
        with open(output_file, 'w', encoding="utf-8") as out:
            # json.dump writes to a file whereas json.dumps returns a string
            log("we are done generated the whole json and dumped it")
            json.dump(results, out, indent=4, ensure_ascii=False)

    def generate_response(self, prompt: str) -> dict[str, Any]:
        """generate one grammar constrained function call"""
        # here we know that my grammar literally starts with call as root for expansion
        # that is why we sent it call it is project specific not a variable that works always
        pda = PDA(self.rules, "call")
        full_prompt=(
            self.system_prompt
            +"\nAvailable functions:\n"
            +json.dumps(self.functions, indent=2)
            +"\nUser:"
            +prompt
            +"\nOutput:\n"
        )

        input_ids = self.model.encode(full_prompt)[0].tolist()
        generated_text = ""

        while not pda.is_complete():
            start = perf_counter()
            logits = self.model.get_logits_from_input_ids(input_ids)
            inference_time = perf_counter() - start

            start = perf_counter()
            masked_logits = self._mask_logits(logits, pda)
            masking_time = perf_counter() - start

            print(
                f"Inference: {inference_time:.3f}s | "
                f"Masking: {masking_time:.3f}s",
                flush=True
            )
            token_id = self._select_token(masked_logits)

            if token_id is None:
                token = pda.force_char()
                self.forced_char_count +=1
                input_ids.extend(self.model.encode(token)[0].tolist())
            else:
                token = self.model.decode([token_id])
                input_ids.append(token_id)

            pda.stacks = pda._simulate_token(token)
            generated_text += token
            log(f"generated token: {token!r}")
        return json.loads(generated_text)

    def _mask_logits(self, logits: list[float], pda: PDA) -> list[float]:
        """mask tokens that violate the current grammar state"""
        if self.prefix_tree is None:
            self._build_prefix_tree(len(logits))

        assert self.prefix_tree is not None
        masked_logits = [float("-inf")] * len(logits)
        pending = [(self.prefix_tree.root, pda.stacks, None)]

        while pending:
            node, stacks, resolved = pending.pop()
            for token_id in node.token_ids:
                masked_logits[token_id] = logits[token_id]

            if not node.children:
                continue

            if resolved is None:
                resolved = pda._resolve(stacks)

            for char, child in node.children.items():
                successors = pda._consume_char(resolved, char)
                if successors:
                    next = resolved if successors == stacks else None
                    pending.append((child, successors, next))
        return masked_logits

    def _select_token(self, masked_logits: list[float]) -> int:
        """select the highest ranking addmissible token"""
        token_id = max(
            range(len(masked_logits)),
            key = lambda i: masked_logits[i]
        )

        if masked_logits[token_id] == float("-inf"):
            return None
        return token_id